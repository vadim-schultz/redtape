"""Nearest assigned members of a candidate, read from the candidate embedding index."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, and_, select
from sqlalchemy.orm import Session

from app.features.resolution.repositories.ports import VectorScanSetup
from app.models.resolution import DocumentMember
from app.models.search import CANONICAL_LOCALE, CandidateEmbedding


@dataclass(frozen=True, slots=True)
class Neighbour:
    """An assigned member near a candidate, with its document and the cosine similarity of the two embeddings."""

    candidate_id: uuid.UUID
    document_id: uuid.UUID
    similarity: float


@dataclass(frozen=True, slots=True)
class NeighbourQuery:
    """The candidate to find neighbours for, the embedding model to compare under, and how many to return."""

    candidate_id: uuid.UUID
    model: str
    limit: int


def nearest_assigned_members(session: Session, query: NeighbourQuery, *, scan: VectorScanSetup) -> list[Neighbour]:
    """Return up to ``query.limit`` assigned members nearest to ``query.candidate_id``, nearest first."""
    vector = _stored_vector(session, query.candidate_id, query.model)
    if vector is None:
        return []
    scan(session, index_enabled=True)
    rows = session.execute(_nearest(vector, query)).all()
    return [
        Neighbour(candidate_id=neighbour_id, document_id=document_id, similarity=1.0 - float(dist))
        for neighbour_id, document_id, dist in rows
    ]


def _stored_vector(session: Session, candidate_id: uuid.UUID, model: str) -> list[float] | None:
    """Return the stored embedding of ``candidate_id`` for ``model``, or None when there is none."""
    return (
        session.execute(
            select(CandidateEmbedding.embedding).where(
                CandidateEmbedding.candidate_id == candidate_id,
                _canonical_for(model),
            )
        )
        .scalars()
        .first()
    )


def _nearest(vector: list[float], query: NeighbourQuery) -> Select:
    """Return the assigned members by cosine distance to ``vector``, excluding the query candidate itself."""
    distance = CandidateEmbedding.embedding.cosine_distance(vector)
    return (
        select(CandidateEmbedding.candidate_id, DocumentMember.document_id, distance.label("dist"))
        .join(DocumentMember, DocumentMember.candidate_id == CandidateEmbedding.candidate_id)
        .where(_canonical_for(query.model), CandidateEmbedding.candidate_id != query.candidate_id)
        .order_by(distance)
        .limit(query.limit)
    )


def _canonical_for(model: str) -> ColumnElement[bool]:
    """Return the predicate for the embeddings of ``model`` in the canonical locale, the only locale neighbours use."""
    return and_(CandidateEmbedding.model == model, CandidateEmbedding.locale == CANONICAL_LOCALE)
