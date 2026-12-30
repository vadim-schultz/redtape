"""Persistence of registry items and service keys: the rows that ``PUT /items`` and ``GET /keys`` read and write."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.features.items.domain.registry_plan import PlannedItem
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin

REGISTRY_COUNTRY_CODE = "DE"
"""The country jurisdiction that registry items are filed under."""
ITEM_SLUG_CONSTRAINT = "uq_document_jurisdiction_slug"


class RegistryRepository:
    """Read and write registry items and service keys on the request session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def country_id(self) -> UUID | None:
        """Return the id of the country that registry items are filed under, or ``None`` when it is not seeded."""
        stmt = select(Jurisdiction.id).where(
            Jurisdiction.kind == JurisdictionKind.COUNTRY, Jurisdiction.code == REGISTRY_COUNTRY_CODE
        )
        return self._session.scalar(stmt)

    def insert_items(self, jurisdiction_id: UUID, items: Sequence[PlannedItem]) -> int:
        """Insert the items whose slug is new; an existing item keeps its first name and kind. Return the created count."""
        if not items:
            return 0
        rows = [
            {
                "jurisdiction_id": jurisdiction_id,
                "slug": item.slug,
                "title_i18n": {"de": item.name},
                "origin": DocumentOrigin.REGISTRY,
                "item_kind": item.item_kind,
            }
            for item in items
        ]
        stmt = (
            pg_insert(Document)
            .values(rows)
            .on_conflict_do_nothing(constraint=ITEM_SLUG_CONSTRAINT)
            .returning(Document.id)
        )
        return len(self._session.scalars(stmt).all())

    def item_ids(self, jurisdiction_id: UUID, slugs: Sequence[str]) -> dict[str, UUID]:
        """Return the id of each registry item with one of ``slugs``, keyed by slug."""
        if not slugs:
            return {}
        stmt = select(Document.slug, Document.id).where(
            Document.jurisdiction_id == jurisdiction_id,
            Document.slug.in_(slugs),
            Document.origin == DocumentOrigin.REGISTRY,
        )
        return {slug: item_id for slug, item_id in self._session.execute(stmt).tuples()}

    def registry_items(self) -> list[tuple[UUID, str, str]]:
        """Return each registry item as ``(id, German name, item kind)``, ordered by slug."""
        stmt = (
            select(Document.id, Document.title_i18n, Document.item_kind)
            .where(Document.origin == DocumentOrigin.REGISTRY)
            .order_by(Document.slug)
        )
        return [
            (item_id, title.get("de", ""), kind or "") for item_id, title, kind in self._session.execute(stmt).tuples()
        ]
