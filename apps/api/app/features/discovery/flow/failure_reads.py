"""The newest failed tasks of a stage, read in one query for the flow."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.discovery import (
    CatalogueService,
    DiscoverySource,
    DiscoveryTask,
    DiscoveryTaskKind,
    DiscoveryTaskStatus,
)

RECENT_FAILURE_LIMIT = 20
"""How many failed tasks one stage lists, so the flow response stays bounded (D7, D14)."""

FailedTask = tuple[DiscoveryTask, DiscoverySource]
"""A failed task with the catalogue source it belongs to."""


def recent_failed_tasks(session: Session, kinds: Sequence[DiscoveryTaskKind]) -> list[FailedTask]:
    """Return up to 20 failed tasks of ``kinds``, newest first; a stage with no task kinds reads nothing."""
    if not kinds:
        return []
    stmt = (
        select(DiscoveryTask, CatalogueService.source)
        .join(CatalogueService, DiscoveryTask.catalogue_service_id == CatalogueService.id)
        .where(DiscoveryTask.kind.in_(kinds), DiscoveryTask.status == DiscoveryTaskStatus.FAILED)
        .order_by(DiscoveryTask.updated_at.desc(), DiscoveryTask.id.desc())
        .limit(RECENT_FAILURE_LIMIT)
    )
    return list(session.execute(stmt).tuples().all())
