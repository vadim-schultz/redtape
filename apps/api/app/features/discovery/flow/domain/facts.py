"""The facts the state rules read, built from what the service read about a stage at one instant."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.features.discovery.domain.budget_status import BudgetStatus
from app.features.discovery.flow.domain.queue_figures import QueueFigures
from app.features.discovery.flow.domain.stage import FlowQueue, Stage
from app.features.discovery.flow.domain.state import StageFacts, run_overdue
from app.features.discovery.flow.domain.thresholds import FlowThresholds
from app.features.discovery.flow.domain.topology import STAGE_BY_ID, upstream_ids
from app.features.discovery.flow.repositories.reads import NO_INTAKE, Intake, LastRun, sum_intakes
from app.models.discovery import DiscoveryTaskKind

SECONDS_PER_HOUR = 3600.0


@dataclass(frozen=True, slots=True)
class StageReading:
    """What the service read about one stage: its queue, its intake, its run, its upstream and its allotment."""

    queue: QueueFigures
    intake: Intake
    last_run: LastRun | None
    last_run_age_hours: float | None
    upstream_overdue: bool
    allotment: BudgetStatus | None


def age_hours(run: LastRun | None, now: datetime) -> float | None:
    """Return how many hours ago ``run`` started, or ``None`` when no run is recorded."""
    return None if run is None else (now - run.started_at).total_seconds() / SECONDS_PER_HOUR


def upstream_overdue(stage: Stage, ages: Mapping[str, float | None], thresholds: FlowThresholds) -> bool:
    """Return whether any stage that feeds ``stage`` has a last run overdue for that stage's own cadence.

    ``ages`` maps each run stage name to the hours since its newest run started.
    """
    return any(_overdue_upstream(STAGE_BY_ID[source], ages, thresholds) for source in upstream_ids(stage.id))


def _overdue_upstream(source: Stage, ages: Mapping[str, float | None], thresholds: FlowThresholds) -> bool:
    return run_overdue(ages.get(source.run_stage.value), source.cadence_hours, thresholds)


def intake_of_stage(
    stage: Stage, tasks: Mapping[DiscoveryTaskKind, Intake], queues: Mapping[FlowQueue, Intake]
) -> Intake:
    """Return the intake of ``stage``: its queue's intake for a queue stage, else the sum over its task kinds."""
    if stage.queue is not None:
        return queues[stage.queue]
    return sum_intakes(tasks.get(kind, NO_INTAKE) for kind in stage.task_kinds)


def stage_facts(reading: StageReading, thresholds: FlowThresholds) -> StageFacts:
    """Return the facts the state rules read for one stage."""
    return StageFacts(
        has_producer=reading.intake.total > 0,
        ready=reading.queue.ready,
        completed_24h=reading.queue.completed_24h,
        failed_24h=reading.queue.failed_24h,
        last_stop_reason=None if reading.last_run is None else reading.last_run.stop_reason,
        last_run_age_hours=reading.last_run_age_hours,
        upstream_overdue=reading.upstream_overdue,
        has_headroom=_has_headroom(reading.allotment, thresholds),
        allotment_full=_is_full(reading.allotment),
    )


def _has_headroom(allotment: BudgetStatus | None, thresholds: FlowThresholds) -> bool:
    """Return whether the allotment has room left; an unlimited one has room until an explicit exhaust."""
    if allotment is None:
        return False
    if allotment.cap is None:
        return not allotment.exhausted
    return _capped_has_headroom(allotment.cap, allotment.remaining, thresholds)


def _capped_has_headroom(cap: int, remaining: Decimal | None, thresholds: FlowThresholds) -> bool:
    """Return whether more than the unused-headroom share of a capped allotment is left."""
    if cap <= 0 or remaining is None:
        return False
    return float(remaining) / cap > thresholds.unused_headroom_share


def _is_full(allotment: BudgetStatus | None) -> bool:
    """Return whether the allotment is exhausted or has nothing left; an unlimited one is full only when exhausted."""
    if allotment is None:
        return False
    return allotment.exhausted or (allotment.remaining is not None and allotment.remaining <= 0)
