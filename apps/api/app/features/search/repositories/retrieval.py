"""The retrievals a search can run: a typed value the service chooses, so no repository branches on a flag.

A document retrieval states its own hits: a candidate's hits join the documents it is a member of, and a registry item
is its own hit, because an item is its own candidate and its own document.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Protocol

from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import Subquery

from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery
from app.features.search.domain.query_embedder import QueryVector
from app.features.search.repositories.alias import alias_leg
from app.features.search.repositories.fusion import fuse, fuse_legs
from app.features.search.repositories.item_keyword import item_keyword_leg
from app.features.search.repositories.item_vector import item_vector_leg
from app.features.search.repositories.keyword import keyword_leg
from app.features.search.repositories.vector import vector_leg
from app.features.search.repositories.vector_scan import apply_vector_scan
from app.models.resolution import DocumentMember
from app.schema.search import SearchMode


class Retrieval(Protocol):
    """A way to find candidates for a query: its mode, its legs within a scope and its session settings."""

    mode: ClassVar[SearchMode]

    @property
    def params(self) -> RetrievalParams:
        """The tunable numbers of this retrieval."""
        ...

    def legs(self, scope: Select | None) -> list[Select]:
        """Return the legs, restricted to the candidate ids ``scope`` selects when it is given."""
        ...

    def prepare(self, session: Session) -> None:
        """Apply the session settings the legs need before the statement runs."""
        ...


@dataclass(frozen=True)
class KeywordRetrieval:
    """Full-text search alone: the flag is off or the query could not be embedded."""

    query: NormalisedQuery
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.KEYWORD

    def legs(self, scope: Select | None) -> list[Select]:
        """Return the keyword leg."""
        return [keyword_leg(self.query, self.params, scope)]

    def prepare(self, session: Session) -> None:
        """Nothing to set: the keyword leg reads GIN indexes with the default planner settings."""


@dataclass(frozen=True)
class HybridRetrieval:
    """Full-text and vector search fused: the query was embedded."""

    query: NormalisedQuery
    vector: QueryVector
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.HYBRID

    def legs(self, scope: Select | None) -> list[Select]:
        """Return the keyword leg and the vector leg."""
        keyword = keyword_leg(self.query, self.params, scope)
        return [keyword, vector_leg(self.vector, self.query.locale, self.params, scope)]

    def prepare(self, session: Session) -> None:
        """Choose the vector scan: iterative HNSW, or an exact scan when the index is off or unsupported."""
        apply_vector_scan(session, index_enabled=self.params.vector_index_enabled)


def fused_relation(retrieval: Retrieval, scope: Select | None) -> Subquery:
    """Return the fused pool ``(candidate_id, rrf, cos, relevance)`` of ``retrieval``."""
    return fuse(retrieval.legs(scope), retrieval.params, retrieval.mode)


def _member_hits(pool: Subquery) -> Select:
    """Return ``(candidate_id, document_id, relevance)`` of each fused candidate and each document it belongs to."""
    return (
        select(pool.c.candidate_id, DocumentMember.document_id, pool.c.relevance)
        .select_from(pool)
        .join(DocumentMember, DocumentMember.candidate_id == pool.c.candidate_id)
    )


def _item_hits(pool: Subquery) -> Select:
    """Return ``(item id, item id, relevance)``: a registry item is its own candidate and its own document."""
    return select(pool.c.candidate_id, pool.c.candidate_id.label("document_id"), pool.c.relevance)


@dataclass(frozen=True)
class DocumentKeywordRetrieval:
    """Document search without a vector: full text over candidates and the alias leg over documents."""

    query: NormalisedQuery
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.KEYWORD

    def legs(self) -> list[Select]:
        """Return the keyword leg and the alias leg, both over every candidate."""
        return [keyword_leg(self.query, self.params, None), alias_leg(self.query, self.params)]

    def prepare(self, session: Session) -> None:
        """Nothing to set: both lexical legs read with the default planner settings."""

    def hits(self) -> Select:
        """Return the member hits of the fused pool: one row for each candidate and document it belongs to."""
        return _member_hits(fuse_legs(self.legs(), self.params))


@dataclass(frozen=True)
class DocumentHybridRetrieval:
    """Document search with a vector: the keyword leg, the alias leg and the vector leg, fused."""

    query: NormalisedQuery
    vector: QueryVector
    params: RetrievalParams
    mode: ClassVar[SearchMode] = SearchMode.HYBRID

    def legs(self) -> list[Select]:
        """Return the keyword leg, the alias leg and the vector leg, each over every candidate."""
        keyword = keyword_leg(self.query, self.params, None)
        return [
            keyword,
            alias_leg(self.query, self.params),
            vector_leg(self.vector, self.query.locale, self.params, None),
        ]

    def prepare(self, session: Session) -> None:
        """Choose the vector scan: iterative HNSW, or an exact scan when the index is off or unsupported."""
        apply_vector_scan(session, index_enabled=self.params.vector_index_enabled)

    def hits(self) -> Select:
        """Return the member hits of the fused pool: one row for each candidate and document it belongs to."""
        return _member_hits(fuse_legs(self.legs(), self.params))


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


DocumentRetrieval = DocumentKeywordRetrieval | DocumentHybridRetrieval | ItemKeywordRetrieval | ItemHybridRetrieval
"""A document search: the keyword or hybrid retrieval of candidates, or the keyword or hybrid one of registry items."""
