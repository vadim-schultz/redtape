"""Excerpts of a candidate: the bundle reader that every read goes through (S6b), and the stored rows that seed a bundle (S6)."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Final
from uuid import UUID

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from app.features.discovery.domain.excerpt_bundle import BundleText, edge_key, mention_key
from app.features.discovery.repositories import DiscoveryRepository
from app.shared.object_store import ObjectStore, ObjectStoreError
from app.shared.static_content import StaticContentInvalidError, StaticContentPointer, StaticContentStore

logger = logging.getLogger(__name__)


class _BundleEntry(BaseModel):
    """One excerpt as the bundle body stores it."""

    excerpt: str
    condition: str | None


_BUNDLE_BODY: Final[TypeAdapter[dict[str, _BundleEntry]]] = TypeAdapter(dict[str, _BundleEntry])


def bundle_pointer(
    storage_key: str | None, content_sha256: str | None, size_bytes: int | None
) -> StaticContentPointer | None:
    """Return the pointer the candidate columns hold, or ``None`` when the candidate has no bundle yet."""
    if storage_key is None or content_sha256 is None or size_bytes is None:
        return None
    return StaticContentPointer(storage_key=storage_key, content_sha256=content_sha256, size_bytes=size_bytes)


class ExcerptBundleReader:
    """Read excerpts from candidate bundles; a bundle that cannot be read gives no excerpts and never raises."""

    def __init__(self, object_store: ObjectStore | None) -> None:
        """Bind the reader to ``object_store``; ``None`` (storage not configured) reads no excerpts."""
        self._blobs = None if object_store is None else StaticContentStore(object_store)

    def texts(self, pointer: StaticContentPointer | None) -> dict[str, BundleText]:
        """Return the excerpts of the bundle at ``pointer``; ``{}`` without a pointer, or when the bundle cannot be read."""
        if pointer is None or self._blobs is None:
            return {}
        try:
            return _decoded(self._blobs.get_json(pointer))
        except (ObjectStoreError, StaticContentInvalidError, ValidationError) as exc:
            logger.warning("excerpt bundle unreadable: key=%s (%s)", pointer.storage_key, exc)
            return {}


def _decoded(body: JsonValue) -> dict[str, BundleText]:
    """Return the excerpts of a decoded bundle body, keyed as the bundle keys them."""
    entries = _BUNDLE_BODY.validate_python(body)
    return {key: BundleText(entry.excerpt, entry.condition) for key, entry in entries.items()}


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
