"""Plan a document search: the fused retrieval over the query embedder, or none when hybrid search is off."""

from __future__ import annotations

from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import normalise_query
from app.features.search.domain.query_embedder import QueryEmbedder
from app.features.search.repositories.retrieval import (
    DocumentHybridRetrieval,
    DocumentKeywordRetrieval,
    DocumentRetrieval,
)


class DocumentSearchPlanner:
    """Turn the ``q`` of a document list into the retrieval that its candidates and aliases are searched with."""

    def __init__(self, embedder: QueryEmbedder, params: RetrievalParams, hybrid_enabled: bool) -> None:
        """Bind the planner to the query ``embedder``, the search ``params`` and the hybrid-search switch."""
        self._embedder = embedder
        self._params = params
        self._hybrid_enabled = hybrid_enabled

    def retrieval_for(self, text: str, locale: str) -> DocumentRetrieval | None:
        """Return the keyword retrieval, or the hybrid one when the query was embedded; ``None`` when search is off."""
        if not self._hybrid_enabled:
            return None
        query = normalise_query(text, locale)
        if query is None:
            return None
        vector = self._embedder.embed(query)
        if vector is None:
            return DocumentKeywordRetrieval(query, self._params)
        return DocumentHybridRetrieval(query, vector, self._params)
