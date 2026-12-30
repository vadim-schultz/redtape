"""Document rows of the resolver: singleton creation, the locked load, the member excerpts and the summary write."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.candidates.domain.roles import role_rank_column
from app.features.discovery.domain.excerpt_bundle import BundledMention, bundle_pointer, mention_key
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, bundled_excerpts
from app.features.documents.services.promotion import store_description_texts
from app.features.documents.services.static_text import StaticTextReader
from app.features.resolution.services.identity import CandidateIdentity
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember, DocumentOrigin
from app.models.search import CANONICAL_LOCALE
from app.shared.object_store import ObjectStore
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


def member_excerpts(session: Session, excerpts: ExcerptBundleReader, document_id: uuid.UUID) -> list[str]:
    """Return the mention excerpts of the members of ``document_id``: the best role first, then the oldest mention.

    Each text is read from its member's bundle; a member without a readable bundle gives an empty text.
    """
    return bundled_excerpts(excerpts, _member_slots(session, document_id))


def _member_slots(session: Session, document_id: uuid.UUID) -> list[BundledMention]:
    """Return the bundle slot of each mention of the members of ``document_id``, in the order the summary reads them."""
    stmt = (
        select(
            DiscoveryCandidateMention.catalogue_service_id,
            DiscoveryCandidateMention.role,
            DiscoveryCandidateMention.source_field,
            DiscoveryDocumentCandidate.excerpt_bundle_storage_key,
            DiscoveryDocumentCandidate.excerpt_bundle_sha256,
            DiscoveryDocumentCandidate.excerpt_bundle_size_bytes,
        )
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryCandidateMention.candidate_id)
        .join(DiscoveryDocumentCandidate, DiscoveryDocumentCandidate.id == DiscoveryCandidateMention.candidate_id)
        .where(DocumentMember.document_id == document_id)
        .order_by(role_rank_column(), DiscoveryCandidateMention.created_at, DiscoveryCandidateMention.id)
    )
    return [
        BundledMention(bundle_pointer(storage_key, sha256, size), mention_key(catalogue_id, role, source_field))
        for catalogue_id, role, source_field, storage_key, sha256, size in session.execute(stmt).tuples()
    ]


@dataclass(frozen=True, slots=True)
class SummaryWrite:
    """One stored summary: its German text, the prompt version that wrote it and the hash of the packet it came from."""

    text: str
    origin: str
    input_hash: str


def write_summary(object_store: ObjectStore | None, document: Document, summary: SummaryWrite) -> bool:
    """Store the summary as the canonical-locale description, with its origin and input hash; return whether it changed.

    The caller holds the row lock. The row changes only when its stored hash differs, so a repeated write of the same
    packet writes nothing. The blob is put before any column changes, so a failed put leaves the row as it was.
    """
    if document.summary_input_hash == summary.input_hash:
        return False
    texts = StaticTextReader(object_store).description_of(document)
    store_description_texts(object_store, document, {**texts, CANONICAL_LOCALE: summary.text})
    document.summary_origin = summary.origin
    document.summary_input_hash = summary.input_hash
    return True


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
