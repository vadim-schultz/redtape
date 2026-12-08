"""Representative: the member whose title a resolved document shows. Its title is copied into the document in the same write."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.resolution.services.documents import load_document_for_update
from app.models.discovery.discovery_candidate_mention import DiscoveryCandidateMention
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.resolution import DocumentMember


def reselect(session: Session, document_id: uuid.UUID) -> None:
    """Make the best member the representative of ``document_id``, and copy that member's title into the document.

    The best member has the most mentions, then the smallest candidate id. D-11 ranks rating first, but D4 reads no
    rating, so the mention count stands in for it. A document with no members keeps its representative and title.
    The stored title changes only when the representative changes. The document row is locked first, so two writes
    that reselect one document cannot both read members before the other's change.
    """
    document = load_document_for_update(session, document_id)
    if document is None:
        raise LookupError(f"document {document_id} does not exist")
    best = _best_member(session, document_id)
    if best is None or document.representative_candidate_id == best.id:
        return
    document.representative_candidate_id = best.id
    document.title_i18n = dict(best.title_i18n)
    session.flush()


def _best_member(session: Session, document_id: uuid.UUID) -> DiscoveryDocumentCandidate | None:
    """Return the member with the most mentions, then the smallest id, or None when the document has no member."""
    rows = session.execute(
        select(DiscoveryDocumentCandidate.id, func.count(DiscoveryCandidateMention.id))
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryDocumentCandidate.id)
        .outerjoin(DiscoveryCandidateMention, DiscoveryCandidateMention.candidate_id == DiscoveryDocumentCandidate.id)
        .where(DocumentMember.document_id == document_id)
        .group_by(DiscoveryDocumentCandidate.id)
    ).all()
    if not rows:
        return None
    best_id, _mentions = min(rows, key=lambda row: (-row[1], row[0]))
    return session.get(DiscoveryDocumentCandidate, best_id)
