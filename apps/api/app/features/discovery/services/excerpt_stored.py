"""Excerpts of a candidate: the bundle reader that every read goes through (S6b), and the stored rows that seed a bundle (S6)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from typing import Final
from uuid import UUID

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.excerpt_bundle import (
    BundledMention,
    BundleText,
    edge_key,
    mention_key,
)
from app.features.discovery.repositories import DiscoveryRepository
from app.shared.object_store import ObjectStore, ObjectStoreError, ObjectStoreUnavailableError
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

        A reader that only shows text takes this path: a store failure gives an empty excerpt and a warning (D-21).
        """
        try:
            return self.required_texts(pointer)
        except (ObjectStoreError, StaticContentInvalidError, ValidationError) as exc:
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


def required_excerpts(reader: ExcerptBundleReader, mentions: Sequence[BundledMention]) -> list[str]:
    """Return the excerpt of each mention for a write that decides from it: a store failure raises instead."""
    return _excerpts_of(reader.required_texts, mentions)


def _excerpts_of(
    read: Callable[[StaticContentPointer], Mapping[str, BundleText]], mentions: Sequence[BundledMention]
) -> list[str]:
    """Return the excerpt of each mention, aligned with ``mentions``; a bundle that several mentions share is read once."""
    cache: dict[str, Mapping[str, BundleText]] = {}
    return [excerpt_of(_texts_once(read, cache, mention.pointer), mention.key) for mention in mentions]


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


def stored_texts(repository: DiscoveryRepository, candidate_id: UUID | None) -> dict[str, BundleText]:
    """Return the excerpts of the mentions and edges of ``candidate_id``; a new candidate has none."""
    if candidate_id is None:
        return {}
    return {**_mention_texts(repository, candidate_id), **_edge_texts(repository, candidate_id)}


def _mention_texts(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpt of each mention of ``candidate_id``, keyed by its mention key."""
    return {
        mention_key(row.mention.catalogue_service_id, row.mention.role, row.mention.source_field): BundleText(
            row.mention.excerpt, row.mention.condition
        )
        for row in repository.list_candidate_mentions(candidate_id)
    }


def _edge_texts(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpt of each edge that ``candidate_id`` has at either end, keyed by its edge key."""
    return {
        edge_key(
            row.edge.parent_candidate_id, row.edge.required_candidate_id, row.edge.catalogue_service_id
        ): BundleText(row.edge.excerpt, row.edge.condition)
        for row in repository.list_candidate_edges(candidate_id)
    }
