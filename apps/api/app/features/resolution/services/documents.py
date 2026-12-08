"""Singleton documents: the document a candidate starts when no existing document reaches the floor."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.resolution.services.identity import CandidateIdentity
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from app.shared.slugs import MAX_SLUG_LENGTH

_SUFFIX_LENGTH = 8


def create_singleton(session: Session, candidate: DiscoveryDocumentCandidate, identity: CandidateIdentity) -> Document:
    """Insert a suggestion-origin document under the identity's key, with the candidate's name as its alias.

    The key is kept as the slug. When another document in the jurisdiction holds it, the slug gets a suffix from
    the candidate id, so the unique slug constraint holds and the key stays stable for this document.
    """
    document = Document(
        jurisdiction_id=candidate.jurisdiction_id,
        slug=_free_slug(session, candidate, identity.key),
        title_i18n=candidate.title_i18n,
        official_url=candidate.official_url,
        origin=DocumentOrigin.SUGGESTION,
        representative_candidate_id=candidate.id,
    )
    session.add(document)
    session.flush()
    session.add(
        DocumentAlias(
            document_id=document.id,
            locale=CANONICAL_LOCALE,
            text=identity.source_title,
            normalized_text=identity.name.value,
            source="candidate",
            confidence=1.0,
        )
    )
    session.flush()
    return document


def _free_slug(session: Session, candidate: DiscoveryDocumentCandidate, key: str) -> str:
    """Return ``key`` when no document of the candidate's jurisdiction holds it, and a suffixed key otherwise."""
    taken = session.scalar(
        select(Document.id).where(Document.jurisdiction_id == candidate.jurisdiction_id, Document.slug == key)
    )
    if taken is None:
        return key
    return f"{key[: MAX_SLUG_LENGTH - _SUFFIX_LENGTH - 1]}-{candidate.id.hex[:_SUFFIX_LENGTH]}"
