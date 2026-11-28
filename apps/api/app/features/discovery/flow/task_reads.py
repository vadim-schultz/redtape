"""The task tallies of the flow: how many tasks of each kind sit in each status, read in one grouped query."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.discovery import DiscoveryTask, DiscoveryTaskKind, DiscoveryTaskStatus

TaskTallies = Mapping[tuple[DiscoveryTaskKind, DiscoveryTaskStatus], int]
"""The task count of each (kind, status) pair that holds at least one task."""


def task_tallies(session: Session) -> dict[tuple[DiscoveryTaskKind, DiscoveryTaskStatus], int]:
    """Return the task count of every (kind, status) pair, from one grouped query over the task table."""
    stmt = select(DiscoveryTask.kind, DiscoveryTask.status, func.count()).group_by(
        DiscoveryTask.kind, DiscoveryTask.status
    )
    return {(kind, status): int(count) for kind, status, count in session.execute(stmt).all()}
