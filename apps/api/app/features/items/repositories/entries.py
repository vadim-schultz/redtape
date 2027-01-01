"""Persistence of the entries and paths of one catalogue row, on the caller's session."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.discovery import CatalogueService
from app.models.items import ServiceRequirement


class EntryRepository:
    """Read and replace the entries of a catalogue row, and set its paths, in the request transaction."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def flush(self) -> None:
        """Write the pending rows, so that a catalogue row inserted in this transaction exists for its entries."""
        self._session.flush()

    def stored_entries(self, catalogue_service_id: uuid.UUID) -> list[ServiceRequirement]:
        """Return the entries of one catalogue row in list order."""
        stmt = (
            select(ServiceRequirement)
            .where(ServiceRequirement.catalogue_service_id == catalogue_service_id)
            .order_by(ServiceRequirement.position)
        )
        return list(self._session.scalars(stmt))

    def replace_entries(self, catalogue_service_id: uuid.UUID, rows: Sequence[ServiceRequirement]) -> None:
        """Delete the entries of one catalogue row, then add ``rows``; no link decision is touched (I10)."""
        self._session.execute(
            delete(ServiceRequirement).where(ServiceRequirement.catalogue_service_id == catalogue_service_id)
        )
        self._session.add_all(rows)

    def set_paths(self, catalogue_service_id: uuid.UUID, paths: list[dict[str, str]]) -> None:
        """Store the complete life-situation paths on the catalogue row."""
        row = self._session.get(CatalogueService, catalogue_service_id)
        if row is not None:
            row.pvog_paths = paths
