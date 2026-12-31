"""Reads of the PVOG paths that the services of a registry item carry (D4a)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models.discovery import CatalogueService
from app.models.items import DocumentServiceKey, EntryLink, ServiceRequirement
from app.shared.taxonomy.pvog_path import PvogPath


class CategoryPathRepository:
    """Read the stored PVOG paths of the services of a registry item."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def paths_of(self, item_id: UUID) -> list[PvogPath]:
        """Return the stored paths of the services of ``item_id``: of its service keys, else of its linked services."""
        stmt = _keyed_paths(item_id) if self._has_service_key(item_id) else _linked_paths(item_id)
        return [
            PvogPath(parent_code=path["parent_code"], leaf_code=path["leaf_code"])
            for stored in self._session.scalars(stmt)
            for path in stored or []
        ]

    def _has_service_key(self, item_id: UUID) -> bool:
        """Return whether ``item_id`` names at least one service key."""
        stmt = select(DocumentServiceKey.leika_key).where(DocumentServiceKey.document_id == item_id).limit(1)
        return self._session.scalar(stmt) is not None


def _keyed_paths(item_id: UUID) -> Select[tuple[list[dict[str, str]] | None]]:
    """Return the path lists of the services that the service keys of ``item_id`` name."""
    return (
        select(CatalogueService.pvog_paths)
        .join(DocumentServiceKey, DocumentServiceKey.leika_key == CatalogueService.steckbrief_key)
        .where(DocumentServiceKey.document_id == item_id)
    )


def _linked_paths(item_id: UUID) -> Select[tuple[list[dict[str, str]] | None]]:
    """Return the path lists of the services whose entries link to ``item_id``, joined by the entry's text hash."""
    return (
        select(CatalogueService.pvog_paths)
        .select_from(EntryLink)
        .join(ServiceRequirement, ServiceRequirement.text_sha256 == EntryLink.text_sha256)
        .join(CatalogueService, CatalogueService.id == ServiceRequirement.catalogue_service_id)
        .where(EntryLink.document_id == item_id)
    )
