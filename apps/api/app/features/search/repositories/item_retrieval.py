"""The retrievals of a registry item search: the item keyword leg, and the hybrid one with the item vector leg (D4b).

An item is its own candidate and its own document, so each hit names the item twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import Subquery

from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery
from app.features.search.domain.query_embedder import QueryVector
from app.features.search.repositories.fusion import fuse_legs
from app.features.search.repositories.item_keyword import item_keyword_leg
from app.features.search.repositories.item_vector import item_vector_leg
from app.features.search.repositories.vector_scan import apply_vector_scan
from app.schema.search import SearchMode


def _item_hits(pool: Subquery) -> Select:
    """Return ``(item id, item id, relevance)``: a registry item is its own candidate and its own document."""
    return select(pool.c.candidate_id, pool.c.candidate_id.label("document_id"), pool.c.relevance)


@dataclass(frozen=True)
class ItemKeywordRetrieval:
    """Registry item search without a vector: full text over the item rows, and the title of an item in any locale."""

    query: NormalisedQuery
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.KEYWORD

    def legs(self) -> list[Select]:
        """Return the item keyword leg."""
        return [item_keyword_leg(self.query, self.params)]

    def prepare(self, session: Session) -> None:
        """Nothing to set: the keyword leg reads the GIN indexes with the default planner settings."""

    def hits(self) -> Select:
        """Return one hit for each fused registry item: the item is both its candidate and its document."""
        return _item_hits(fuse_legs(self.legs(), self.params))


@dataclass(frozen=True)
class ItemHybridRetrieval:
    """Registry item search with a vector: the item keyword leg and the item vector leg, fused."""

    query: NormalisedQuery
    vector: QueryVector
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.HYBRID

    def legs(self) -> list[Select]:
        """Return the item keyword leg and the item vector leg."""
        return [item_keyword_leg(self.query, self.params), item_vector_leg(self.vector, self.params)]

    def prepare(self, session: Session) -> None:
        """Choose the vector scan: iterative HNSW, or an exact scan when the index is off or unsupported."""
        apply_vector_scan(session, index_enabled=self.params.vector_index_enabled)

    def hits(self) -> Select:
        """Return one hit for each fused registry item: the item is both its candidate and its document."""
        return _item_hits(fuse_legs(self.legs(), self.params))
