"""Singleton documents: the document a candidate starts when no existing document reaches the floor."""

from __future__ import annotations

import uuid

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
    document = _document_row(session, candidate, identity.key)
    session.add(document)
    session.flush()
    session.add(_alias_row(identity, document.id))
    session.flush()
    return document


def load_document_for_update(session: Session, document_id: uuid.UUID) -> Document | None:
    """Return the document, locked until the transaction ends, or None when it does not exist.

    The session flushes first, because the read below refreshes rows it already holds and would discard their pending
    changes. The row is read again even when the session already holds it, so the lock is always taken.
    """
    session.flush()
    return session.scalar(
        select(Document).where(Document.id == document_id).with_for_update().execution_options(populate_existing=True)
    )


def _document_row(session: Session, candidate: DiscoveryDocumentCandidate, key: str) -> Document:
    """Return an unsaved suggestion-origin document of the candidate, under a slug that is free in its jurisdiction."""
    return Document(
        jurisdiction_id=candidate.jurisdiction_id,
        slug=_free_slug(session, candidate, key),
        title_i18n=candidate.title_i18n,
        official_url=candidate.official_url,
        origin=DocumentOrigin.SUGGESTION,
        representative_candidate_id=candidate.id,
    )


def _alias_row(identity: CandidateIdentity, document_id: uuid.UUID) -> DocumentAlias:
    """Return an unsaved alias that holds the candidate's own name in the canonical locale."""
    return DocumentAlias(
        document_id=document_id,
        locale=CANONICAL_LOCALE,
        text=identity.source_title,
        normalized_text=identity.name.value,
        source="candidate",
        confidence=1.0,
    )


def _free_slug(session: Session, candidate: DiscoveryDocumentCandidate, key: str) -> str:
    """Return ``key`` when no document of the candidate's jurisdiction holds it, and a suffixed key otherwise."""
    taken = session.scalar(
        select(Document.id).where(Document.jurisdiction_id == candidate.jurisdiction_id, Document.slug == key)
    )
    if taken is None:
        return key
    return f"{key[: MAX_SLUG_LENGTH - _SUFFIX_LENGTH - 1]}-{candidate.id.hex[:_SUFFIX_LENGTH]}"
