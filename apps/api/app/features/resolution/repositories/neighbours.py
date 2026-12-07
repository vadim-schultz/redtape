"""Nearest assigned members of a candidate, read from the candidate embedding index."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class Neighbour:
    """An assigned member near a candidate, with its document and the cosine similarity of the two embeddings."""

    candidate_id: uuid.UUID
    document_id: uuid.UUID
    similarity: float


def nearest_assigned_members(session: Session, *, candidate_id: uuid.UUID, model: str, limit: int) -> list[Neighbour]:
    """Return up to ``limit`` assigned members nearest to ``candidate_id``, nearest first."""
    raise NotImplementedError
