"""Plan a registry item search: the item keyword retrieval, and the hybrid one when the query was embedded."""

from __future__ import annotations

from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import normalise_query
from app.features.search.domain.query_embedder import QueryEmbedder
from app.features.search.repositories.item_retrieval import ItemHybridRetrieval, ItemKeywordRetrieval
from app.features.search.repositories.retrieval import DocumentRetrieval


class ItemSearchPlanner:
    """Turn the ``q`` of a registry list into the retrieval that its items are searched with.

    Item search runs whether or not hybrid search is on: the switch only decides whether the query is embedded.
    """

    def __init__(self, embedder: QueryEmbedder, params: RetrievalParams, hybrid_enabled: bool) -> None:
        """Bind the planner to the query ``embedder``, the search ``params`` and the hybrid-search switch."""
        self._embedder = embedder
        self._params = params
        self._hybrid_enabled = hybrid_enabled

    def retrieval_for(self, text: str, locale: str) -> DocumentRetrieval | None:
        """Return the item retrieval of the query ``text``, or ``None`` when the query holds no text."""
        query = normalise_query(text, locale)
        if query is None:
            return None
        vector = self._embedder.embed(query) if self._hybrid_enabled else None
        if vector is None:
            return ItemKeywordRetrieval(query, self._params)
        return ItemHybridRetrieval(query, vector, self._params)
