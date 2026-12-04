"""Persist fair-selection phase transitions and run the settlement hook."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TypeAlias

from prometheus_client import Counter, Histogram
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.features.fair_selection.domain.pipelines import PIPELINE_TASKS
from app.features.metrics.adapters.fair_selection_metrics import increment_phase_transition
from app.models.fair_selection_state import FairSelectionState
from app.models.search import WorkTaskStatus

# Prometheus metrics. The completed-transition counter lives in app.features.metrics.adapters.fair_selection_metrics:
# registering the same metric name twice in one process raises DuplicateTimeseries.
phase_transition_duration = Histogram(
    "fair_selection_phase_transition_duration_seconds",
    "Duration of phase transition operation",
    ["pipeline"],
)

phase_transition_blocked = Counter(
    "fair_selection_phase_transition_blocked_total",
    "Count of phase transitions blocked due to unmet conditions",
    ["pipeline", "from_phase", "to_phase", "reason"],
)


# ============================================================================
# Production Implementation: State Transitions (C3)
# ============================================================================


@contextmanager
def _session_scope(session: Session | None) -> Iterator[Session]:
    """Yield ``session``, or a new session that this scope closes on exit."""
    s = session or SessionLocal()
    try:
        yield s
    finally:
        if session is None:
            s.close()


def check_phase_one_complete(pipeline: str, session: Session | None = None) -> bool:
    """Check if all documents have ≥1 completed task per pipeline.

    Args:
        pipeline: Name of pipeline ('translation', 'embedding', 'discovery', etc.)
        session: SQLAlchemy session. If None, creates a new one.

    Returns:
        True if all documents have ≥1 completed task; False otherwise.
    """
    if pipeline not in PIPELINE_TASKS:
        raise ValueError(f"Unknown pipeline: {pipeline}")

    task_model, entity_col = PIPELINE_TASKS[pipeline]

    with _session_scope(session) as s:
        # Count total unique entities tracked for this pipeline
        total_entities = (
            s.query(func.count(func.distinct(FairSelectionState.entity_id)))
            .filter(FairSelectionState.pipeline == pipeline)
            .scalar()
            or 0
        )

        if total_entities == 0:
            return True  # No entities = vacuously true

        # Count unique entities with ≥1 completed task
        completed_entities = (
            s.query(func.count(func.distinct(entity_col)))
            .filter(task_model.status == WorkTaskStatus.COMPLETED)
            .scalar()
            or 0
        )

        return completed_entities >= total_entities


def _check_phase_two_complete(pipeline: str, session: Session | None = None) -> bool:
    """Check if all phase 2 tasks are completed.

    Args:
        pipeline: Pipeline name.
        session: SQLAlchemy session. If None, creates a new one.

    Returns:
        True if all phase 2 entities are complete; False otherwise.
    """
    # Simplified: check if all phase 2 entities have completed all their tasks
    # For now, return False to be conservative
    return False


def _check_phase_three_exists(pipeline: str, session: Session | None = None) -> bool:
    """Check if any phase 3 items exist for this pipeline.

    Args:
        pipeline: Pipeline name.
        session: SQLAlchemy session. If None, creates a new one.

    Returns:
        True if phase 3 items exist; False otherwise.
    """
    with _session_scope(session) as s:
        phase_three_count = (
            s.query(FairSelectionState)
            .filter(
                FairSelectionState.pipeline == pipeline,
                FairSelectionState.phase == 3,
            )
            .count()
        )

        return phase_three_count > 0


@dataclass(frozen=True)
class _PhaseMove:
    """One requested change of phase for every entity of a pipeline."""

    pipeline: str
    from_phase: int
    to_phase: int


_BlockCheck: TypeAlias = Callable[[str, Session], str | None]


def _breadth_first_blocker(pipeline: str, session: Session) -> str | None:
    """Return why phase 1 → 2 is blocked, or None when every entity has a completed task."""
    return None if check_phase_one_complete(pipeline, session=session) else "incomplete_coverage"


def _depth_first_blocker(pipeline: str, session: Session) -> str | None:
    """Return why phase 2 → 3 is blocked, or None when phase 2 is complete."""
    return None if _check_phase_two_complete(pipeline, session=session) else "incomplete_phase_two"


def _refresh_reset_blocker(pipeline: str, session: Session) -> str | None:
    """Return why phase 3 → 1 is blocked, or None when no phase 3 item remains."""
    return "phase_three_exists" if _check_phase_three_exists(pipeline, session=session) else None


# The one table of allowed transitions and the check that each one must pass.
_TRANSITION_BLOCKERS: dict[tuple[int, int], _BlockCheck] = {
    (1, 2): _breadth_first_blocker,
    (2, 3): _depth_first_blocker,
    (3, 1): _refresh_reset_blocker,
}


def _blocker_for(move: _PhaseMove) -> _BlockCheck:
    """Return the block check of ``move``.

    Raises:
        ValueError: The transition is not in the table.
    """
    blocker = _TRANSITION_BLOCKERS.get((move.from_phase, move.to_phase))
    if blocker is None:
        raise ValueError(f"Invalid transition: phase {move.from_phase} → {move.to_phase}")
    return blocker


def _record_blocked(move: _PhaseMove, reason: str) -> None:
    """Count one transition that a block check stopped."""
    phase_transition_blocked.labels(
        pipeline=move.pipeline,
        from_phase=move.from_phase,
        to_phase=move.to_phase,
        reason=reason,
    ).inc()


def _advance_entities(session: Session, move: _PhaseMove) -> int:
    """Set every entity of ``move`` in its ``from_phase`` to ``to_phase``; return the row count."""
    return (
        session.query(FairSelectionState)
        .filter(
            FairSelectionState.pipeline == move.pipeline,
            FairSelectionState.phase == move.from_phase,
        )
        .update(
            {FairSelectionState.phase: move.to_phase, FairSelectionState.updated_at: func.now()},
            synchronize_session=False,
        )
    )


def _record_transition(move: _PhaseMove, start_time: float) -> None:
    """Count one completed transition and observe how long it took."""
    duration = time.time() - start_time
    increment_phase_transition(move.pipeline, move.from_phase, move.to_phase)
    phase_transition_duration.labels(pipeline=move.pipeline).observe(duration)


def transition_phase(
    pipeline: str,
    from_phase: int,
    to_phase: int,
    session: Session | None = None,
) -> int:
    """Advance all entities in a pipeline from one phase to another if conditions are met.

    **Phase 1 → 2**: Triggered when all entities have ≥1 completed task.
    **Phase 2 → 3**: Triggered when all phase 2 tasks are completed.
    **Phase 3 → 1** (loop): If no phase 3 items remain after all phase 2 done.

    Args:
        pipeline: Pipeline name ('translation', 'embedding', 'discovery', etc.)
        from_phase: Current phase (1, 2, or 3).
        to_phase: Target phase (1, 2, or 3).
        session: SQLAlchemy session. If None, creates a new one.

    Returns:
        Number of rows updated.

    Raises:
        ValueError: Invalid phase transition or pipeline.
    """
    start_time = time.time()
    move = _PhaseMove(pipeline, from_phase, to_phase)
    blocker = _blocker_for(move)

    with _session_scope(session) as s:
        blocked_reason = blocker(pipeline, s)
        if blocked_reason is not None:
            _record_blocked(move, blocked_reason)
            return 0

        updated = _advance_entities(s, move)
        s.commit()
        _record_transition(move, start_time)
        return updated


def on_task_settled(
    pipeline: str,
    entity_id: uuid.UUID,
    task_status: str,  # 'COMPLETED', 'FAILED', etc.
    session: Session | None = None,
) -> None:
    """Handle a task settlement (completed or failed).

    Checks if this settlement allows a phase transition, and triggers
    automatic advancement if criteria are met.

    Args:
        pipeline: Pipeline that settled the task.
        entity_id: Candidate or catalogue_service_id.
        task_status: Final status of the task.
        session: SQLAlchemy session. If None, creates a new one.
    """
    if task_status != "COMPLETED":
        return  # Only phase transitions on completion

    # Attempt phase 1 → 2 transition
    transition_phase(pipeline, from_phase=1, to_phase=2, session=session)

    # Note: Phase 2 → 3 may happen during periodic audit, not on every task
