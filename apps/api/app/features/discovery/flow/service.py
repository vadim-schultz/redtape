"""The admin view of the pipeline flow: every stage with its state, the edges, the allotments and the unused headroom."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.config import settings
from app.features.discovery.flow.domain.context import Gathered
from app.features.discovery.flow.domain.facts import (
    StageReading,
    age_hours,
    intake_of_stage,
    stage_facts,
    upstream_overdue,
)
from app.features.discovery.flow.domain.present import (
    StageView,
    allotment_read,
    edge_read,
    stage_read,
    unused_headroom_reads,
)
from app.features.discovery.flow.domain.queue_figures import FigureSource, QueueFigures, sum_locales
from app.features.discovery.flow.domain.spend import spend_by_resource
from app.features.discovery.flow.domain.stage import FlowQueue, Stage
from app.features.discovery.flow.domain.state import StageFacts, classify_stage
from app.features.discovery.flow.domain.summary import read_summary
from app.features.discovery.flow.domain.thresholds import DEFAULT_THRESHOLDS
from app.features.discovery.flow.domain.topology import EDGES, STAGES
from app.features.discovery.flow.domain.translation import Denominators, coverage_of, translation_read
from app.features.discovery.flow.repositories.failure_reads import recent_failed_tasks
from app.features.discovery.flow.repositories.queues import QueueFigureReader
from app.features.discovery.flow.repositories.reads import FlowReads, Intake
from app.features.discovery.flow.repositories.task_reads import task_tallies
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.artifact_read import ArtifactReadService
from app.features.discovery.services.budgets import BudgetService
from app.features.search.domain.clock import Clock, utc_now
from app.features.search.services.queue import EmbeddingQueue
from app.features.translation.services.coverage import read_coverage
from app.features.translation.services.queue import TranslationQueue
from app.features.translation.services.snapshot_queue import SnapshotQueue
from app.schema.discovery.flow import FlowResponse
from app.schema.translation.admin import TranslationCoverageResponse

LOOKBACK = timedelta(hours=24)
"""The window the intake, the spend and the 24 h counts are taken over."""


@dataclass(frozen=True, slots=True)
class FlowSources:
    """What the flow reads from: the discovery repository, the budget ledger and the artifact reads the page queue needs."""

    repository: DiscoveryRepository
    budgets: BudgetService
    artifacts: ArtifactReadService


def translation_coverage(session: Session, now: datetime) -> TranslationCoverageResponse:
    """Shape the counts of every configured target locale as of ``now``; write nothing."""
    counts = read_coverage(session, now)
    denominators = Denominators(counts.card_denominator, counts.snapshot_denominator)
    return coverage_of(counts.cards, counts.snapshots, denominators)


def _figure_sources(session: Session, artifacts: ArtifactReadService) -> dict[FlowQueue, FigureSource]:
    """Return the figure source of each table-backed flow queue, each measured through ``session``."""
    return {
        FlowQueue.EMBEDDING: partial(_embedding_figures, session),
        FlowQueue.CARD_TRANSLATION: partial(_card_figures, session),
        FlowQueue.PAGE_TRANSLATION: partial(_page_figures, session, artifacts),
    }


def _embedding_figures(session: Session, now: datetime) -> QueueFigures:
    summary = EmbeddingQueue(session, _pinned(now)).summary(settings.embedding_model)
    return QueueFigures(summary.pending_ready, summary.completed_24h, summary.failed_24h)


def _card_figures(session: Session, now: datetime) -> QueueFigures:
    return sum_locales(TranslationQueue(session, _pinned(now), object_store=None).summary().locales)


def _page_figures(session: Session, artifacts: ArtifactReadService, now: datetime) -> QueueFigures:
    return sum_locales(SnapshotQueue(session, artifacts, _pinned(now)).summary().locales)


def _pinned(now: datetime) -> Clock:
    """Return a clock that always reads ``now``, so every queue of one response is measured at the same instant."""
    return lambda: now


class FlowService:
    """Describe the pipeline from the stored queues, runs and budget ledger; it writes nothing."""

    def __init__(self, sources: FlowSources, clock: Clock = utc_now) -> None:
        """Bind the service to ``sources`` for the queues, runs and allotments, and to ``clock`` for the instant it reads."""
        self._budgets = sources.budgets
        self._clock = clock
        self._repository = sources.repository
        self._reads = FlowReads(sources.repository.session)
        figures = _figure_sources(sources.repository.session, sources.artifacts)
        self._queues = QueueFigureReader(sources.repository, figures)

    def flow(self) -> FlowResponse:
        """Return every stage's state and last run, the edges, the allotments, the headroom and the summary totals."""
        gathered = self._gather(self._clock())
        facts = {stage.id: self._facts(stage, gathered) for stage in STAGES}
        states = {stage.id: classify_stage(stage, facts[stage.id], DEFAULT_THRESHOLDS) for stage in STAGES}
        return FlowResponse(
            stages=[stage_read(StageView(stage, states[stage.id], facts[stage.id], gathered)) for stage in STAGES],
            edges=[edge_read(edge, gathered.intake) for edge in EDGES],
            allotments=[
                allotment_read(status, gathered.spend.get(status.resource.value, {}))
                for status in gathered.allotments.values()
            ],
            unused_headroom=unused_headroom_reads(STAGES, facts),
            translation=translation_read(gathered.translation),
            **read_summary(self._repository).model_dump(),
        )

    def _gather(self, now: datetime) -> Gathered:
        runs = self._reads.latest_runs()
        session = self._repository.session
        return Gathered(
            now=now,
            runs=runs,
            ages={name: age_hours(run, now) for name, run in runs.items()},
            intake=self._stage_intake(now),
            allotments={status.resource: status for status in self._budgets.snapshot(now)},
            spend=spend_by_resource(self._reads.spend_since(now - LOOKBACK)),
            tallies=task_tallies(session),
            failures={stage.id: recent_failed_tasks(session, stage.task_kinds) for stage in STAGES},
            translation=translation_coverage(session, now),
        )

    def _stage_intake(self, now: datetime) -> dict[str, Intake]:
        since = now - LOOKBACK
        tasks = self._reads.task_intake(since)
        queues = self._reads.queue_intake(
            since, model=settings.embedding_model, locales=settings.translation_target_locale_codes
        )
        return {stage.id: intake_of_stage(stage, tasks, queues) for stage in STAGES}

    def _facts(self, stage: Stage, gathered: Gathered) -> StageFacts:
        reading = StageReading(
            queue=self._queues.figures(stage, gathered.now),
            intake=gathered.intake[stage.id],
            last_run=gathered.last_run(stage),
            last_run_age_hours=gathered.last_run_age(stage),
            upstream_overdue=upstream_overdue(stage, gathered.ages, DEFAULT_THRESHOLDS),
            allotment=None if stage.allotment is None else gathered.allotments[stage.allotment],
        )
        return stage_facts(reading, DEFAULT_THRESHOLDS)
