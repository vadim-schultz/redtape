"""Singleton documents: the document a candidate starts when no existing document reaches the floor."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentOrigin


def create_document(session: Session, candidate: DiscoveryDocumentCandidate, *, slug: str) -> Document:
    """Insert and return a suggestion-origin document in the candidate's jurisdiction, under ``slug``."""
    document = Document(
        jurisdiction_id=candidate.jurisdiction_id,
        slug=slug,
        title_i18n=candidate.title_i18n,
        official_url=candidate.official_url,
        origin=DocumentOrigin.SUGGESTION,
        representative_candidate_id=candidate.id,
    )
    session.add(document)
    session.flush()
    return document
