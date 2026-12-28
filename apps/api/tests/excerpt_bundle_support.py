"""Test support: write a candidate's excerpt bundle from its rows, as the S6 writer does, so the readers have bytes to serve."""

from __future__ import annotations

from app.features.discovery.domain.excerpt_bundle import EXCERPT_BUNDLE_KIND, bundle_body
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.excerpt_stored import stored_texts
from app.models.discovery import DiscoveryDocumentCandidate
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session


def write_bundle(store: ObjectStore, session: Session, candidate: DiscoveryDocumentCandidate) -> None:
    """Put the bundle of ``candidate`` from its rows, and point the candidate at it."""
    texts = stored_texts(DiscoveryRepository(session), candidate.id)
    entity = f"{candidate.jurisdiction_id}/{candidate.key}"
    pointer = StaticContentStore(store).put_json(EXCERPT_BUNDLE_KIND, entity, bundle_body(texts))
    candidate.set_excerpt_bundle_pointer(pointer)
    session.flush()
