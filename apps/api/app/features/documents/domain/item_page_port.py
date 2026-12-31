"""The item page reads that a document detail carries: the page of a registry item and one window of its used-for lines (D3a)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.schema.items.page import ItemPage, UsedForPage


class ItemPagePort(Protocol):
    """Read the item page of a registry document; a document that is not a registry item has none."""

    def page(self, document_id: UUID) -> ItemPage | None:
        """Return the item page of ``document_id``, or ``None`` when the row is not a registry item."""
        ...

    def used_for(self, document_id: UUID, *, offset: int, limit: int) -> UsedForPage | None:
        """Return one window of the used-for lines of ``document_id``, or ``None`` when it is not a registry item."""
        ...
