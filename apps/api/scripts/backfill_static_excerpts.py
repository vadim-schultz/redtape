"""Backfill the excerpt bundle of each candidate that has mentions or edges (S6)."""

from __future__ import annotations

import uuid

from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.shared.static_content import StaticContentStore
from sqlalchemy import exists, or_
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_bundle(session: Session, blobs: StaticContentStore, candidate_id: uuid.UUID) -> None:
    """Stub until the green change: writes the candidate's excerpt bundle and points the candidate at it."""


SOURCE = ColumnSource(
    name="discovery_document_candidate.excerpt_bundle",
    id_column=DiscoveryDocumentCandidate.id,
    pending=DiscoveryDocumentCandidate.excerpt_bundle_storage_key.is_(None)
    & or_(
        exists().where(DiscoveryCandidateMention.candidate_id == DiscoveryDocumentCandidate.id),
        exists().where(DiscoveryCandidateEdge.parent_candidate_id == DiscoveryDocumentCandidate.id),
        exists().where(DiscoveryCandidateEdge.required_candidate_id == DiscoveryDocumentCandidate.id),
    ),
    pointer=PointerColumns(
        DiscoveryDocumentCandidate.excerpt_bundle_storage_key, DiscoveryDocumentCandidate.excerpt_bundle_sha256
    ),
    writer=_write_bundle,
)
SOURCES = (SOURCE,)
