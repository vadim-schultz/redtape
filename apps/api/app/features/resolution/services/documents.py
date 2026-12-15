"""Document rows of the resolver: singleton creation, the locked load, the member excerpts and the summary write."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.features.candidates.domain.roles import role_rank_column
from app.features.resolution.services.identity import CandidateIdentity
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember, DocumentOrigin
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


def member_excerpts(session: Session, document_id: uuid.UUID) -> list[str]:
    """Return the mention excerpts of the members of ``document_id``: the best role first, then the oldest mention."""
    stmt = (
        select(DiscoveryCandidateMention.excerpt)
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryCandidateMention.candidate_id)
        .where(DocumentMember.document_id == document_id)
        .order_by(role_rank_column(), DiscoveryCandidateMention.created_at, DiscoveryCandidateMention.id)
    )
    return list(session.scalars(stmt).all())


@dataclass(frozen=True, slots=True)
class SummaryWrite:
    """One stored summary: its German text, the prompt version that wrote it and the hash of the packet it came from."""

    text: str
    origin: str
    input_hash: str


def write_summary(session: Session, document_id: uuid.UUID, summary: SummaryWrite) -> bool:
    """Write the summary, its origin and its input hash in one UPDATE; return whether the row changed.

    The row changes only when its stored hash differs, so a repeated write of the same packet writes nothing.
    """
    stmt = (
        update(Document)
        .where(Document.id == document_id, Document.summary_input_hash.is_distinct_from(summary.input_hash))
        .values(
            description_i18n=Document.description_i18n.concat(func.jsonb_build_object(CANONICAL_LOCALE, summary.text)),
            summary_origin=summary.origin,
            summary_input_hash=summary.input_hash,
        )
        .returning(Document.id)
    )
    return session.execute(stmt).first() is not None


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
