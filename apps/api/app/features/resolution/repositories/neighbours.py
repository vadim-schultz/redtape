"""Nearest assigned members of a candidate, read from the candidate embedding index."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.features.search.repositories.vector_scan import apply_vector_scan
from app.models.resolution import DocumentMember
from app.models.search import CandidateEmbedding


@dataclass(frozen=True, slots=True)
class Neighbour:
    """An assigned member near a candidate, with its document and the cosine similarity of the two embeddings."""

    candidate_id: uuid.UUID
    document_id: uuid.UUID
    similarity: float


def nearest_assigned_members(session: Session, *, candidate_id: uuid.UUID, model: str, limit: int) -> list[Neighbour]:
    """Return up to ``limit`` assigned members nearest to ``candidate_id``, nearest first."""
    vector = _stored_vector(session, candidate_id, model)
    if vector is None:
        return []
    apply_vector_scan(session, index_enabled=True)
    rows = session.execute(_nearest(vector, candidate_id, model, limit)).all()
    return [
        Neighbour(candidate_id=neighbour_id, document_id=document_id, similarity=1.0 - float(dist))
        for neighbour_id, document_id, dist in rows
    ]


def _stored_vector(session: Session, candidate_id: uuid.UUID, model: str) -> list[float] | None:
    """Return the stored embedding of ``candidate_id`` for ``model``, or None when there is none."""
    return (
        session.execute(
            select(CandidateEmbedding.embedding).where(
                CandidateEmbedding.candidate_id == candidate_id, CandidateEmbedding.model == model
            )
        )
        .scalars()
        .first()
    )


def _nearest(vector: list[float], candidate_id: uuid.UUID, model: str, limit: int) -> Select:
    """Return the assigned members by cosine distance to ``vector``, excluding ``candidate_id`` itself."""
    distance = CandidateEmbedding.embedding.cosine_distance(vector)
    return (
        select(CandidateEmbedding.candidate_id, DocumentMember.document_id, distance.label("dist"))
        .join(DocumentMember, DocumentMember.candidate_id == CandidateEmbedding.candidate_id)
        .where(CandidateEmbedding.model == model, CandidateEmbedding.candidate_id != candidate_id)
        .order_by(distance)
        .limit(limit)
    )
