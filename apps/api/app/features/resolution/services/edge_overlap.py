"""Edge overlap: the share of far-end documents that a candidate and a document have in common."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Collection, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.resolution.repositories.edges import edge_neighbourhood
from app.models.resolution import DocumentMember


def edge_overlaps(
    session: Session, candidate_id: uuid.UUID, document_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, float]:
    """Return the Jaccard overlap of the far-end documents of ``candidate_id`` and of each document's members.

    A document has no entry when either side has no far-end document, because a missing edge is neutral, not zero.
    """
    members = _members_by_document(session, document_ids)
    near_ids = {candidate_id, *(member for group in members.values() for member in group)}
    far_ends = _far_documents(session, near_ids)
    own = far_ends.get(candidate_id, set())
    overlaps: dict[uuid.UUID, float] = {}
    for document_id in document_ids:
        overlap = _jaccard(own, _union(far_ends, members.get(document_id, set())))
        if overlap is not None:
            overlaps[document_id] = overlap
    return overlaps


def _members_by_document(session: Session, document_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, set[uuid.UUID]]:
    """Return the member candidates of each document in ``document_ids``."""
    grouped: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    rows = session.execute(
        select(DocumentMember.document_id, DocumentMember.candidate_id).where(
            DocumentMember.document_id.in_(document_ids)
        )
    ).all()
    for document_id, candidate_id in rows:
        grouped[document_id].add(candidate_id)
    return grouped


def _far_documents(session: Session, near_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, set[uuid.UUID]]:
    """Return the far-end documents of each near candidate, over edges in both directions."""
    grouped: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for end in edge_neighbourhood(session, candidate_ids=near_ids):
        grouped[end.near_candidate_id].add(end.document_id)
    return grouped


def _union(far_ends: dict[uuid.UUID, set[uuid.UUID]], near_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """Return the far-end documents of all the near candidates in ``near_ids``."""
    return set().union(*(far_ends.get(near_id, set()) for near_id in near_ids))


def _jaccard(left: set[uuid.UUID], right: set[uuid.UUID]) -> float | None:
    """Return the Jaccard index of two sets, or None when either is empty."""
    if not left or not right:
        return None
    return len(left & right) / len(left | right)
