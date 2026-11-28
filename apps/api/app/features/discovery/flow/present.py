"""Shape the flow's domain values into the response models the admin route serves."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.features.discovery.budgets import BudgetStatus
from app.features.discovery.flow.context import Gathered
from app.features.discovery.flow.failure_reads import FailedTask
from app.features.discovery.flow.reads import Intake, LastRun
from app.features.discovery.flow.stage import Edge, Stage
from app.features.discovery.flow.state import StageFacts, StageState
from app.features.discovery.flow.task_reads import TaskTallies
from app.models.discovery import DiscoveryTaskKind, DiscoveryTaskStatus
from app.schema.discovery.flow import (
    FlowAllotmentRead,
    FlowEdgeRead,
    FlowFailureRead,
    FlowHeadroomRead,
    FlowLastRunRead,
    FlowStageRead,
)
from app.schema.discovery.read import TaskCountsRead


def last_run_read(run: LastRun | None) -> FlowLastRunRead | None:
    """Return the response form of ``run``, or ``None`` when the stage has no recorded run."""
    if run is None:
        return None
    return FlowLastRunRead(
        status=run.status.value, stop_reason=run.stop_reason, started_at=run.started_at, finished_at=run.finished_at
    )


def stage_tasks_read(stage: Stage, tallies: TaskTallies) -> TaskCountsRead | None:
    """Return the task counts of the kinds of ``stage``, or ``None`` for a queue stage, which holds no task rows."""
    if stage.queue is not None:
        return None
    tally = _stage_tally(stage.task_kinds, tallies)
    return TaskCountsRead(
        total=tally.total(),
        pending=tally[DiscoveryTaskStatus.PENDING],
        claimed=tally[DiscoveryTaskStatus.CLAIMED],
        completed=tally[DiscoveryTaskStatus.COMPLETED],
        failed=tally[DiscoveryTaskStatus.FAILED],
    )


def _stage_tally(kinds: Sequence[DiscoveryTaskKind], tallies: TaskTallies) -> Counter[DiscoveryTaskStatus]:
    """Sum the tallies of ``kinds`` per status, so a stage's counts are the sum over its kinds."""
    tally: Counter[DiscoveryTaskStatus] = Counter()
    for (kind, status), count in tallies.items():
        if kind in kinds:
            tally[status] += count
    return tally


def failure_read(failed: FailedTask) -> FlowFailureRead:
    """Return the response form of one failed task with its catalogue source."""
    task, source = failed
    return FlowFailureRead(
        id=task.id,
        kind=task.kind,
        source=source,
        target_url=task.target_url,
        attempt_count=task.attempt_count,
        result_note=task.result_note,
        updated_at=task.updated_at,
    )


@dataclass(frozen=True, slots=True)
class StageView:
    """One stage as the response shows it: its definition, its state, its facts and the flow's gathered reads."""

    stage: Stage
    state: StageState
    facts: StageFacts
    gathered: Gathered


def stage_read(view: StageView) -> FlowStageRead:
    """Return the response form of one stage: its state, ready work, last run, task counts and newest failures."""
    stage, gathered = view.stage, view.gathered
    return FlowStageRead(
        id=stage.id,
        label=stage.label,
        state=view.state.value,
        ready=view.facts.ready,
        failed_24h=view.facts.failed_24h,
        last_run=last_run_read(gathered.last_run(stage)),
        tasks=stage_tasks_read(stage, gathered.tallies),
        recent_failures=[failure_read(failed) for failed in gathered.failures[stage.id]],
    )


def edge_read(edge: Edge, intake: Mapping[str, Intake]) -> FlowEdgeRead:
    """Return the response form of ``edge``; its count is the intake of the stage it feeds."""
    return FlowEdgeRead.model_validate(
        {
            "from": edge.source,
            "to": edge.target,
            "tasks_created_24h": intake[edge.target].created_24h,
            "manual_only": edge.manual_only,
        }
    )


def allotment_read(status: BudgetStatus, spent: Mapping[str, float]) -> FlowAllotmentRead:
    """Return the response form of one allotment with its period, its exhausted flag and the spend of the last day."""
    return FlowAllotmentRead(
        resource=status.resource.value,
        period=status.period,
        exhausted=status.exhausted,
        used=float(status.used),
        cap=status.cap,
        spent_by_stage=dict(spent),
    )


def unused_headroom_reads(stages: Sequence[Stage], facts: Mapping[str, StageFacts]) -> list[FlowHeadroomRead]:
    """Return one entry per stage with ready work whose allotment still has headroom above the unused share."""
    return [
        FlowHeadroomRead(resource=stage.allotment.value, stage=stage.id)
        for stage in stages
        if stage.allotment is not None and facts[stage.id].has_headroom and facts[stage.id].has_ready_work
    ]
