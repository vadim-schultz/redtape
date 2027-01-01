"""Reads and writes of the registry category links of a registry item (D4a)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final
from uuid import UUID

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.taxonomy import Category, document_category

REGISTRY_SOURCE: Final = "registry"
"""The ``document_category.source`` of a link that a refresh writes; the other links of a row keep their source."""


class CategoryRepository:
    """Replace the registry category links of a registry item."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the request session."""
        self._session = session

    def replace_registry_links(self, item_id: UUID, scores: Mapping[str, float]) -> int:
        """Set the registry links of ``item_id`` to ``scores``; return how many rows changed, zero when they match.

        The item row is locked first, so two refreshes of one item cannot both insert the same link.
        """
        self._lock_item(item_id)
        if self._registry_links(item_id) == dict(scores):
            return 0
        deleted = self._delete_registry_links(item_id)
        self._insert_links(item_id, scores)
        return deleted + len(scores)

    def _lock_item(self, item_id: UUID) -> None:
        """Lock the item row until the transaction ends."""
        self._session.execute(select(Document.id).where(Document.id == item_id).with_for_update())

    def _registry_links(self, item_id: UUID) -> dict[str, float]:
        """Return the registry links of ``item_id`` keyed by category code."""
        stmt = (
            select(Category.code, document_category.c.confidence)
            .join(Category, Category.id == document_category.c.category_id)
            .where(document_category.c.document_id == item_id, document_category.c.source == REGISTRY_SOURCE)
        )
        return dict(self._session.execute(stmt).tuples().all())

    def _delete_registry_links(self, item_id: UUID) -> int:
        """Delete the registry links of ``item_id`` and return how many rows went."""
        stmt = (
            delete(document_category)
            .where(document_category.c.document_id == item_id, document_category.c.source == REGISTRY_SOURCE)
            .returning(document_category.c.category_id)
        )
        return len(self._session.execute(stmt).all())

    def _insert_links(self, item_id: UUID, scores: Mapping[str, float]) -> None:
        """Insert one registry link for each score; an unknown category code is refused before any row is written."""
        if not scores:
            return
        known = self._category_ids(scores)
        rows = [
            {"document_id": item_id, "category_id": known[code], "confidence": confidence, "source": REGISTRY_SOURCE}
            for code, confidence in scores.items()
        ]
        self._session.execute(insert(document_category), rows)

    def _category_ids(self, codes: Iterable[str]) -> dict[str, UUID]:
        """Return the id of each category code; raise ``ValueError`` naming every code the contract does not hold."""
        wanted = list(codes)
        known = dict(
            self._session.execute(select(Category.code, Category.id).where(Category.code.in_(wanted))).tuples().all()
        )
        unknown = sorted(set(wanted) - set(known))
        if unknown:
            raise ValueError(f"Unknown category code(s): {', '.join(unknown)}")
        return known
