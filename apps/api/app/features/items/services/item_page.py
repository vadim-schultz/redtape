"""Assemble the item page of a registry item and the windows of its used-for lines (D3a)."""

from __future__ import annotations

import uuid

from app.features.items.domain.item_page import need_lines, service_items, service_order, use_lines
from app.features.items.repositories.item_page import ItemPageRepository
from app.schema.items.page import MAX_USED_FOR, ItemPage, UsedForPage


class ItemPageService:
    """Build the item page of a registry item; a document that is not a registry item has none."""

    def __init__(self, repository: ItemPageRepository) -> None:
        """Bind the service to its repository."""
        self._repo = repository

    def page(self, document_id: uuid.UUID) -> ItemPage | None:
        """Return the item page of the registry item ``document_id``, or ``None`` when it is not an item."""
        kind = self._repo.item_kind(document_id)
        if kind is None:
            return None
        services = self._repo.services_of(document_id)
        facts = self._repo.entry_facts(services)
        keys = self._repo.use_keys(document_id, offset=0, limit=MAX_USED_FOR)
        return ItemPage(
            kind=kind,
            needs=need_lines(document_id, sorted(facts, key=lambda fact: service_order(fact.occurrence.service))),
            used_for=use_lines(keys, self._repo.use_occurrences(document_id, keys)),
            used_for_total=self._repo.use_total(document_id),
            services=service_items(services),
        )

    def used_for(self, document_id: uuid.UUID, *, offset: int, limit: int) -> UsedForPage | None:
        """Return one window of the used-for lines of the registry item ``document_id``, or ``None`` for another row."""
        if self._repo.item_kind(document_id) is None:
            return None
        keys = self._repo.use_keys(document_id, offset=offset, limit=limit)
        lines = use_lines(keys, self._repo.use_occurrences(document_id, keys))
        return UsedForPage(lines=lines, total=self._repo.use_total(document_id))
