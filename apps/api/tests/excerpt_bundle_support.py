"""Test support: write a candidate's excerpt bundle from its rows, as the S6 writer does, so the readers have bytes to serve."""

from __future__ import annotations

from typing import Final
from uuid import UUID

from app.features.discovery.domain.excerpt_bundle import (
    EXCERPT_BUNDLE_KIND,
    BundleText,
    bundle_body,
    bundle_pointer,
    edge_key,
    mention_key,
)
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.models.discovery import DiscoveryDocumentCandidate
from app.shared.object_store import ObjectStore
from app.shared.object_store import provider as object_store_provider
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session


def stored_texts_of(candidate: DiscoveryDocumentCandidate) -> dict[str, BundleText]:
    """Return the excerpts and conditions that the bundle of ``candidate`` holds, read through its pointer (S14).

    The rows keep no excerpt or condition, so a test that checks one reads the bundle from the store the routes serve.
    """
    store = object_store_provider.get_object_store()
    assert store is not None
    pointer = bundle_pointer(
        candidate.excerpt_bundle_storage_key, candidate.excerpt_bundle_sha256, candidate.excerpt_bundle_size_bytes
    )
    return ExcerptBundleReader(store).required_texts(pointer)


_FIXTURE_TEXTS: dict[UUID, BundleText] = {}
"""The excerpt and condition of each fixture mention or edge, by row id: the rows no longer hold them (S14)."""
_NO_TEXT: Final = BundleText("", None)


def remember_text(row_id: UUID, excerpt: str, condition: str | None = None) -> None:
    """Keep the excerpt and condition that the fixture row ``row_id`` stands for, so the bundle written from it holds them."""
    _FIXTURE_TEXTS[row_id] = BundleText(excerpt, condition)


def write_bundle(store: ObjectStore, session: Session, candidate: DiscoveryDocumentCandidate) -> None:
    """Put the bundle of ``candidate`` from the excerpts its fixture rows stand for, and point the candidate at it."""
    texts = _texts_of_rows(DiscoveryRepository(session), candidate.id)
    entity = f"{candidate.jurisdiction_id}/{candidate.key}"
    pointer = StaticContentStore(store).put_json(EXCERPT_BUNDLE_KIND, entity, bundle_body(texts))
    candidate.set_excerpt_bundle_pointer(pointer)
    session.flush()


def _texts_of_rows(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpts of the mention and edge rows that fixtures wrote, keyed as the bundle keys them."""
    mentions = {
        mention_key(row.mention.catalogue_service_id, row.mention.role, row.mention.source_field): _FIXTURE_TEXTS.get(
            row.mention.id, _NO_TEXT
        )
        for row in repository.list_candidate_mentions(candidate_id)
    }
    edges = {
        edge_key(row.edge.parent_candidate_id, row.edge.required_candidate_id, row.edge.catalogue_service_id): (
            _FIXTURE_TEXTS.get(row.edge.id, _NO_TEXT)
        )
        for row in repository.list_candidate_edges(candidate_id)
    }
    return {**mentions, **edges}
