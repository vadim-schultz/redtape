"""Page parameters and the task presence check of a catalogue row."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from app.features.discovery.repositories.base import SessionRepository
from app.models.discovery import (
    DiscoveryTask,
)


@dataclass(frozen=True, slots=True)
class Page:
    """Offset and limit of one result page."""

    offset: int
    limit: int


class TaskListingRepository(SessionRepository):
    """List and count tasks together with their catalogue source."""

    def catalogue_has_tasks(self, catalogue_id: UUID) -> bool:
        """Return whether one catalogue row has at least one task."""
        stmt = select(select(DiscoveryTask.id).where(DiscoveryTask.catalogue_service_id == catalogue_id).exists())
        return bool(self._session.scalar(stmt))
