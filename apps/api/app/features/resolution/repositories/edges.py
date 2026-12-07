"""Edge neighbourhood: the documents at the far ends of the requirement edges of some candidates."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import Select, select, union_all
from sqlalchemy.orm import Session

from app.models.discovery.discovery_candidate_edge import DiscoveryCandidateEdge
from app.models.resolution import DocumentMember


@dataclass(frozen=True, slots=True)
class EdgeEnd:
    """One far end of a requirement edge: the candidate on the near side, the far candidate and its document."""

    near_candidate_id: uuid.UUID
    far_candidate_id: uuid.UUID
    document_id: uuid.UUID


def edge_neighbourhood(session: Session, *, candidate_ids: Collection[uuid.UUID]) -> list[EdgeEnd]:
    """Return the edges of ``candidate_ids`` in both directions, each with its far end mapped to a document.

    A far end without a membership is dropped.
    """
    rows = session.execute(union_all(_parent_side(candidate_ids), _required_side(candidate_ids))).all()
    return [
        EdgeEnd(near_candidate_id=near, far_candidate_id=far, document_id=document_id)
        for near, far, document_id in rows
    ]


def _parent_side(candidate_ids: Collection[uuid.UUID]) -> Select:
    """Return the far end, a required candidate, of each edge whose parent is in ``candidate_ids``."""
    return (
        select(
            DiscoveryCandidateEdge.parent_candidate_id,
            DiscoveryCandidateEdge.required_candidate_id,
            DocumentMember.document_id,
        )
        .select_from(DiscoveryCandidateEdge)
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryCandidateEdge.required_candidate_id)
        .where(DiscoveryCandidateEdge.parent_candidate_id.in_(candidate_ids))
    )


def _required_side(candidate_ids: Collection[uuid.UUID]) -> Select:
    """Return the far end, a parent candidate, of each edge whose required candidate is in ``candidate_ids``."""
    return (
        select(
            DiscoveryCandidateEdge.required_candidate_id,
            DiscoveryCandidateEdge.parent_candidate_id,
            DocumentMember.document_id,
        )
        .select_from(DiscoveryCandidateEdge)
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryCandidateEdge.parent_candidate_id)
        .where(DiscoveryCandidateEdge.required_candidate_id.in_(candidate_ids))
    )
