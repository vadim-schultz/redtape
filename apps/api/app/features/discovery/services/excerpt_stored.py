"""Excerpts of a candidate: the bundle reader that every read goes through (S6b), and the stored rows that seed a bundle (S6)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from typing import Final

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.excerpt_bundle import (
    BundledMention,
    BundleText,
    bundle_pointer,
)
from app.models.discovery import DiscoveryDocumentCandidate
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentInvalidError, StaticContentPointer, StaticContentStore

logger = logging.getLogger(__name__)


class _BundleEntry(BaseModel):
    """One excerpt as the bundle body stores it."""

    excerpt: str
    condition: str | None


_BUNDLE_BODY: Final[TypeAdapter[dict[str, _BundleEntry]]] = TypeAdapter(dict[str, _BundleEntry])


class ExcerptBundleReader:
    """Read excerpts from candidate bundles; a bundle that cannot be read gives no excerpts and never raises."""

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the reader to ``object_store``; ``None`` (storage not configured) reads no excerpts."""
        self._blobs = None if object_store is None else StaticContentStore(object_store)

    def texts(self, pointer: StaticContentPointer | None) -> dict[str, BundleText]:
        """Return the excerpts of the bundle at ``pointer``; ``{}`` without a pointer, or when the bundle cannot be read.

        A reader that only shows text takes this path: a store outage gives an empty excerpt and a warning (D-21). A
        pointer whose blob is missing raises ``ObjectNotFoundError`` (D-39).
        """
        try:
            return self.required_texts(pointer)
        except (ObjectStoreUnavailableError, StaticContentInvalidError, ValidationError) as exc:
            logger.warning("excerpt bundle unreadable: key=%s (%s)", _key_of(pointer), exc)
            return {}

    def required_texts(self, pointer: StaticContentPointer | None) -> dict[str, BundleText]:
        """Return the excerpts of the bundle at ``pointer``; ``{}`` without a pointer, and raise when the bundle cannot be read.

        A write that decides from a stored text takes this path, so a store failure hands its work back instead of
        deciding from an empty excerpt.
        """
        if pointer is None:
            return {}
        if self._blobs is None:
            raise ObjectStoreUnavailableError("Object store is not configured; the excerpt bundle cannot be read")
        return _decoded(self._blobs.get_json(pointer))


def _decoded(body: JsonValue) -> dict[str, BundleText]:
    """Return the excerpts of a decoded bundle body, keyed as the bundle keys them."""
    entries = _BUNDLE_BODY.validate_python(body)
    return {key: BundleText(entry.excerpt, entry.condition) for key, entry in entries.items()}


def bundled_excerpts(reader: ExcerptBundleReader, mentions: Sequence[BundledMention]) -> list[str]:
    """Return the excerpt of each mention for a reader that shows text: a store failure gives an empty excerpt (D-21)."""
    return _excerpts_of(reader.texts, mentions)


def bundled_entries(reader: ExcerptBundleReader, mentions: Sequence[BundledMention]) -> list[BundleText]:
    """Return the excerpt and the condition of each mention, for a reader that shows text (D-21: a store failure gives empty)."""
    return _entries_of(reader.texts, mentions)


def required_excerpts(reader: ExcerptBundleReader, mentions: Sequence[BundledMention]) -> list[str]:
    """Return the excerpt of each mention for a write that decides from it: a store failure raises instead."""
    return [text.excerpt for text in _entries_of(reader.required_texts, mentions)]


def _excerpts_of(
    read: Callable[[StaticContentPointer], Mapping[str, BundleText]], mentions: Sequence[BundledMention]
) -> list[str]:
    """Return the excerpt of each mention, aligned with ``mentions``."""
    return [text.excerpt for text in _entries_of(read, mentions)]


def _entries_of(
    read: Callable[[StaticContentPointer], Mapping[str, BundleText]], mentions: Sequence[BundledMention]
) -> list[BundleText]:
    """Return the stored text of each mention, aligned with ``mentions``; a bundle that several mentions share is read once."""
    cache: dict[str, Mapping[str, BundleText]] = {}
    return [_entry_of(_texts_once(read, cache, mention.pointer), mention.key) for mention in mentions]


def _entry_of(texts: Mapping[str, BundleText], key: str) -> BundleText:
    """Return the stored text under ``key``, or an empty excerpt with no condition when the bundle holds none."""
    return texts.get(key, _NO_TEXT)


_NO_TEXT: Final = BundleText("", None)


def _texts_once(
    read: Callable[[StaticContentPointer], Mapping[str, BundleText]],
    cache: MutableMapping[str, Mapping[str, BundleText]],
    pointer: StaticContentPointer | None,
) -> Mapping[str, BundleText]:
    """Return the excerpts of the bundle at ``pointer``, read from the store the first time only."""
    if pointer is None:
        return {}
    if pointer.storage_key not in cache:
        cache[pointer.storage_key] = read(pointer)
    return cache[pointer.storage_key]


def _key_of(pointer: StaticContentPointer | None) -> str:
    """Return the storage key of ``pointer`` for a log line, or ``-`` without a pointer."""
    return "-" if pointer is None else pointer.storage_key


def excerpt_of(texts: Mapping[str, BundleText], key: str) -> str:
    """Return the excerpt the bundle holds under ``key``, or ``""`` when it holds none."""
    text = texts.get(key)
    return "" if text is None else text.excerpt


def stored_texts(reader: ExcerptBundleReader, candidate: DiscoveryDocumentCandidate | None) -> dict[str, BundleText]:
    """Return the excerpts that the bundle of ``candidate`` holds, read through its pointer; a new candidate has none.

    The bundle is the one copy of the excerpts (S14), so a write merges into it, not into the mention and edge rows.
    """
    if candidate is None:
        return {}
    pointer = bundle_pointer(
        candidate.excerpt_bundle_storage_key, candidate.excerpt_bundle_sha256, candidate.excerpt_bundle_size_bytes
    )
    return reader.required_texts(pointer)
