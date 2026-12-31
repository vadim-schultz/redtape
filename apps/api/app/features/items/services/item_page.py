"""Assemble the item page of a registry item and the windows of its used-for lines, in the requested locale (D4a)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.features.items.domain.item_facts import ServiceFact, UseKey
from app.features.items.domain.item_page import need_lines, service_items, service_order, use_lines
from app.features.items.domain.page_texts import lines_texts, page_texts
from app.features.items.domain.page_translation import TranslationLookup, translated_lines, translated_page
from app.features.items.repositories.item_page import ItemPageRepository
from app.features.items.repositories.item_page_uses import ItemUseRepository
from app.schema.items.page import MAX_USED_FOR, ItemLine, ItemPage, UsedForPage


class ItemPageService:
    """Build the item page of a registry item in a locale; a document that is not a registry item has none."""

    def __init__(
        self, repository: ItemPageRepository, uses: ItemUseRepository, translations: TranslationLookup
    ) -> None:
        """Bind the service to the page repository, the use repository and the stored translations."""
        self._repo = repository
        self._uses = uses
        self._translations = translations

    def page(self, document_id: uuid.UUID, *, locale: str) -> ItemPage | None:
        """Return the item page of the registry item ``document_id`` in ``locale``, or ``None`` when it is not an item."""
        kind = self._repo.item_kind(document_id)
        if kind is None:
            return None
        services = self._repo.services_of(document_id)
        keys = self._uses.use_keys(document_id, offset=0, limit=MAX_USED_FOR)
        page = ItemPage(
            kind=kind,
            needs=self._needs(document_id, services),
            used_for=self._lines(document_id, keys),
            used_for_total=self._uses.use_total(document_id),
            services=service_items(services),
        )
        translations = self._translations.translations_of(page_texts(page, page.used_for), locale)
        return translated_page(page, translations)

    def used_for(self, document_id: uuid.UUID, *, offset: int, limit: int, locale: str) -> UsedForPage | None:
        """Return one window of the used-for lines of the registry item ``document_id`` in ``locale``, or ``None`` for another row."""
        if self._repo.item_kind(document_id) is None:
            return None
        lines = self._window(document_id, offset=offset, limit=limit)
        translations = self._translations.translations_of(lines_texts(lines), locale)
        return UsedForPage(lines=translated_lines(lines, translations), total=self._uses.use_total(document_id))

    def all_used_for(self, document_id: uuid.UUID) -> list[ItemLine]:
        """Return every used-for line of the registry item ``document_id`` in German, read window by window until one is empty."""
        lines: list[ItemLine] = []
        while window := self._window(document_id, offset=len(lines), limit=MAX_USED_FOR):
            lines.extend(window)
        return lines

    def _window(self, document_id: uuid.UUID, *, offset: int, limit: int) -> list[ItemLine]:
        """Return one window of the used-for lines of ``document_id`` in German, or an empty list past the last one."""
        return self._lines(document_id, self._uses.use_keys(document_id, offset=offset, limit=limit))

    def _needs(self, document_id: uuid.UUID, services: Sequence[ServiceFact]) -> list[ItemLine]:
        """Return the needs of the item, read in page order: the federal service first, then by level and external id."""
        facts = sorted(self._repo.entry_facts(services), key=lambda fact: service_order(fact.occurrence.service))
        return need_lines(document_id, facts)

    def _lines(self, document_id: uuid.UUID, keys: Sequence[UseKey]) -> list[ItemLine]:
        """Return the used-for lines of ``keys``, each with the uses that fall into it."""
        return use_lines(keys, self._uses.use_occurrences(document_id, keys))
