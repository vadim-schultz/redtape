"""Keep the search text of each registry item current: its text blobs, and the rows that name them (D4b)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final
from uuid import UUID

from pydantic import TypeAdapter

from app.features.search.domain.item_text import build_item_german, build_item_translated
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE, BuiltText
from app.features.search.repositories.item_search import ItemSearchRepository, ItemSource
from app.features.search.services.search import SEARCH_TEXT_KIND
from app.models.search import CANONICAL_LOCALE
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore

_TEXT_MAP: Final[TypeAdapter[dict[str, str]]] = TypeAdapter(dict[str, str])
"""The text map of a description blob: one German text under its locale key."""


class ItemSearchTextService:
    """Build the search text of each registry item in every locale its name has, and write the texts that changed."""

    def __init__(self, repository: ItemSearchRepository, object_store: ObjectStore | None) -> None:
        """Bind the service to the item reads and writes; a ``None`` store raises :class:`ObjectStoreUnavailableError`."""
        self._repo = repository
        self._blobs = StaticContentStore(object_store)

    def refresh_items(self, document_ids: Sequence[UUID]) -> int:
        """Write the search texts of ``document_ids`` whose hash changed, and return how many rows changed."""
        written = 0
        for source in self._repo.sources(document_ids):
            written += sum(1 for built in self._texts_of(source) if self._write(source.document_id, built))
        return written

    def _texts_of(self, source: ItemSource) -> list[BuiltText]:
        """Return the German text of ``source`` and its text in each other locale its name has."""
        german = build_item_german(source.names.get(CANONICAL_LOCALE, ""), self._description(source), source.titles)
        texts = [german] if german is not None else []
        for locale in sorted(locale for locale in source.names if _is_translated(locale)):
            found = self._repo.translations(source.titles, locale)
            titles = [found[title] for title in source.titles if title in found]
            built = build_item_translated(locale, source.names[locale], titles)
            if built is not None:
                texts.append(built)
        return texts

    def _description(self, source: ItemSource) -> str:
        """Return the German description behind the pointer of ``source``, or ``""`` when the item has none."""
        if source.description is None:
            return ""
        return _TEXT_MAP.validate_python(self._blobs.get_json(source.description)).get(CANONICAL_LOCALE, "")

    def _write(self, document_id: UUID, built: BuiltText) -> bool:
        """Put the blob of ``built``, then write its row, when the stored hash differs; return whether the row changed."""
        if self._repo.stored_hash(document_id, built.locale) == built.content_hash:
            return False
        pointer = self._blobs.put_json(SEARCH_TEXT_KIND, f"{document_id}/{built.locale}", {"text": built.text})
        return self._repo.upsert(document_id, built, pointer)


def _is_translated(locale: str) -> bool:
    """Return whether ``locale`` is a translated search locale, other than the canonical German."""
    return locale != CANONICAL_LOCALE and locale in TS_CONFIG_BY_LOCALE
