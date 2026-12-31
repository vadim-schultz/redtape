"""Assemble the item page of a registry item and the windows of its used-for lines (D3a)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.features.items.domain.item_facts import ServiceFact, UseKey
from app.features.items.domain.item_page import need_lines, service_items, service_order, use_lines
from app.features.items.repositories.item_page import ItemPageRepository
from app.features.items.repositories.item_page_uses import ItemUseRepository
from app.schema.items.page import MAX_USED_FOR, ItemLine, ItemPage, UsedForPage


class ItemPageService:
    """Build the item page of a registry item; a document that is not a registry item has none."""

    def __init__(self, repository: ItemPageRepository, uses: ItemUseRepository) -> None:
        """Bind the service to the page repository and the use repository."""
        self._repo = repository
        self._uses = uses

    def page(self, document_id: uuid.UUID) -> ItemPage | None:
        """Return the item page of the registry item ``document_id``, or ``None`` when it is not an item."""
        kind = self._repo.item_kind(document_id)
        if kind is None:
            return None
        services = self._repo.services_of(document_id)
        keys = self._uses.use_keys(document_id, offset=0, limit=MAX_USED_FOR)
        return ItemPage(
            kind=kind,
            needs=self._needs(document_id, services),
            used_for=self._used_lines(document_id, keys),
            used_for_total=self._uses.use_total(document_id),
            services=service_items(services),
        )

    def used_for(self, document_id: uuid.UUID, *, offset: int, limit: int) -> UsedForPage | None:
        """Return one window of the used-for lines of the registry item ``document_id``, or ``None`` for another row."""
        if self._repo.item_kind(document_id) is None:
            return None
        keys = self._uses.use_keys(document_id, offset=offset, limit=limit)
        return UsedForPage(lines=self._used_lines(document_id, keys), total=self._uses.use_total(document_id))

    def all_used_for(self, document_id: uuid.UUID) -> list[ItemLine]:
        """Return every used-for line of the registry item ``document_id``, read window by window until one is empty."""
        lines: list[ItemLine] = []
        window = self.used_for(document_id, offset=0, limit=MAX_USED_FOR)
        while window is not None and window.lines:
            lines.extend(window.lines)
            window = self.used_for(document_id, offset=len(lines), limit=MAX_USED_FOR)
        return lines

    def _needs(self, document_id: uuid.UUID, services: Sequence[ServiceFact]) -> list[ItemLine]:
        """Return the needs of the item, read in page order: the federal service first, then by level and external id."""
        facts = sorted(self._repo.entry_facts(services), key=lambda fact: service_order(fact.occurrence.service))
        return need_lines(document_id, facts)

    def _used_lines(self, document_id: uuid.UUID, keys: Sequence[UseKey]) -> list[ItemLine]:
        """Return the used-for lines of ``keys``, each with the uses that fall into it."""
        return use_lines(keys, self._uses.use_occurrences(document_id, keys))
