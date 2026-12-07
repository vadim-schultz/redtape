"""Edge neighbourhood: the documents at the far ends of the requirement edges of some candidates."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from sqlalchemy import Row, Select, select, union_all
from sqlalchemy.orm import InstrumentedAttribute, Session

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
    parent = DiscoveryCandidateEdge.parent_candidate_id
    required = DiscoveryCandidateEdge.required_candidate_id
    rows = session.execute(union_all(_ends(parent, required, candidate_ids), _ends(required, parent, candidate_ids)))
    return _to_ends(rows.all())


def _ends(
    near: InstrumentedAttribute[uuid.UUID], far: InstrumentedAttribute[uuid.UUID], candidate_ids: Collection[uuid.UUID]
) -> Select:
    """Return the far end of each edge whose ``near`` end is in ``candidate_ids``, with the far end's document."""
    return (
        select(near, far, DocumentMember.document_id)
        .select_from(DiscoveryCandidateEdge)
        .join(DocumentMember, DocumentMember.candidate_id == far)
        .where(near.in_(candidate_ids))
    )


def _to_ends(rows: Iterable[Row[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]]) -> list[EdgeEnd]:
    """Map each ``(near, far, document_id)`` row of the edge query to an :class:`EdgeEnd`."""
    return [
        EdgeEnd(near_candidate_id=near, far_candidate_id=far, document_id=document_id)
        for near, far, document_id in rows
    ]
