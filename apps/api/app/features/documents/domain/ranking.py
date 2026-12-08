"""Rank the documents of a search: each document takes the relevance of its best member."""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple
from uuid import UUID


class MemberHit(NamedTuple):
    """One candidate of a document search's pool, with the document it belongs to and its relevance."""

    candidate_id: UUID
    document_id: UUID
    relevance: float


def best_first(hits: Iterable[MemberHit]) -> tuple[UUID, ...]:
    """Return the ids of the documents of ``hits``, best first: each document ranks by its best member, then by id."""
    best: dict[UUID, float] = {}
    for hit in hits:
        best[hit.document_id] = max(best.get(hit.document_id, 0.0), hit.relevance)
    return tuple(sorted(best, key=lambda document_id: (-best[document_id], document_id)))
