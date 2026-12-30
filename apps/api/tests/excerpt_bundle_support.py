"""Test support: write a candidate's excerpt bundle from its rows, as the S6 writer does, so the readers have bytes to serve."""

from __future__ import annotations

from uuid import UUID

from app.features.discovery.domain.excerpt_bundle import (
    EXCERPT_BUNDLE_KIND,
    BundleText,
    bundle_body,
    edge_key,
    mention_key,
)
from app.features.discovery.repositories import DiscoveryRepository
from app.models.discovery import DiscoveryDocumentCandidate
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session


def write_bundle(store: ObjectStore, session: Session, candidate: DiscoveryDocumentCandidate) -> None:
    """Put the bundle of ``candidate`` from the excerpts its fixture rows hold, and point the candidate at it."""
    texts = _texts_of_rows(DiscoveryRepository(session), candidate.id)
    entity = f"{candidate.jurisdiction_id}/{candidate.key}"
    pointer = StaticContentStore(store).put_json(EXCERPT_BUNDLE_KIND, entity, bundle_body(texts))
    candidate.set_excerpt_bundle_pointer(pointer)
    session.flush()


def _texts_of_rows(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpts of the mention and edge rows that fixtures wrote, keyed as the bundle keys them."""
    mentions = {
        mention_key(row.mention.catalogue_service_id, row.mention.role, row.mention.source_field): BundleText(
            row.mention.excerpt or "", row.mention.condition
        )
        for row in repository.list_candidate_mentions(candidate_id)
    }
    edges = {
        edge_key(
            row.edge.parent_candidate_id, row.edge.required_candidate_id, row.edge.catalogue_service_id
        ): BundleText(row.edge.excerpt or "", row.edge.condition)
        for row in repository.list_candidate_edges(candidate_id)
    }
    return {**mentions, **edges}
