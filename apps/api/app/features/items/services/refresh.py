"""The refresh of registry items: one page of items runs each step in order, and the tallies add up (D4a)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.features.items.domain.refresh import RefreshStep, RefreshTally
from app.features.items.repositories.description import DescriptionRepository
from app.schema.items.refresh import RefreshResponse


class RefreshService:
    """Refresh one page of registry items, after ``cursor``, with the steps it was built with."""

    def __init__(self, items: DescriptionRepository, steps: Sequence[RefreshStep]) -> None:
        """Bind the service to the item page reads and to the steps, which run in the order given."""
        self._items = items
        self._steps = tuple(steps)

    def refresh(self, *, cursor: UUID | None, limit: int) -> RefreshResponse:
        """Run every step over the page and return the tally; ``next_cursor`` is the last id of a full page, else ``None``."""
        page = self._items.registry_page(after=cursor, limit=limit)
        ids = [row.document_id for row in page]
        tally = sum((step.run(ids) for step in self._steps), RefreshTally())
        return RefreshResponse(
            categories=tally.categories,
            translation_tasks=tally.translation_tasks,
            search_texts=tally.search_texts,
            next_cursor=ids[-1] if len(page) == limit else None,
        )
