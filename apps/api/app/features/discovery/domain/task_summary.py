"""Task summary values: the status totals and the queue counts that the operator views read back."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TaskStatusCounts:
    """Task totals grouped by current status."""

    total: int
    pending: int
    claimed: int
    completed: int
    failed: int


@dataclass(frozen=True, slots=True)
class TaskSummary:
    """Queue counts for a set of task kinds; ``claimed`` includes the ``claimed_stale`` leases.

    ``oldest_pending_age_seconds`` is the age of the oldest ready task (``None`` when none is ready); the 24 h counts
    are the tasks completed or failed within the last day.
    """

    pending_ready: int
    pending_delayed: int
    claimed: int
    claimed_stale: int
    completed: int
    failed: int
    oldest_pending_age_seconds: float | None = None
    completed_24h: int = 0
    failed_24h: int = 0
