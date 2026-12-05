"""Decide how a list request is answered: browse, legacy title match, keyword search or hybrid search."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import NamedTuple

from app.features.candidates.repositories import PublicCandidateFilter
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery, normalise_query
from app.features.search.domain.query_embedder import QueryEmbedder
from app.features.search.repositories.retrieval import HybridRetrieval, KeywordRetrieval, Retrieval
from app.schema.search import SearchMode


class SearchPlan(NamedTuple):
    """The filter a list request runs and the search mode its answer is labelled with."""

    card_filter: PublicCandidateFilter
    mode: SearchMode


PlanUnit = Callable[["SearchPlanner", PublicCandidateFilter, str], SearchPlan]


def _browse(_planner: SearchPlanner, card_filter: PublicCandidateFilter, _locale: str) -> SearchPlan:
    """Answer a list without a query: nothing is matched by title and nothing is searched."""
    return SearchPlan(replace(card_filter, q=None), SearchMode.BROWSE)


def _title_match(_planner: SearchPlanner, card_filter: PublicCandidateFilter, _locale: str) -> SearchPlan:
    """Answer with the legacy title match, which stays in ``q`` while hybrid search is off."""
    return SearchPlan(card_filter, SearchMode.KEYWORD)


def _search(planner: SearchPlanner, card_filter: PublicCandidateFilter, locale: str) -> SearchPlan:
    """Answer the query with the retrieval the embedder allows, or browse when it normalises to nothing.

    Only the route of a set ``q`` reaches this unit, so ``q`` is text here.
    """
    query = normalise_query(card_filter.q or "", locale)
    if query is None:
        return _browse(planner, card_filter, locale)
    retrieval = planner.retrieval_for(query)
    return SearchPlan(replace(card_filter, q=None, search=retrieval), retrieval.mode)


# One unit per search mode, selected by (``q`` is missing, hybrid search is on).
_ROUTES: Mapping[tuple[bool, bool], PlanUnit] = {
    (True, False): _browse,
    (True, True): _browse,
    (False, False): _title_match,
    (False, True): _search,
}


@dataclass(frozen=True, slots=True)
class SearchPlanner:
    """Turn the ``q`` of a filter into the typed retrieval the repository runs, and name the mode it answers in.

    Without ``hybrid_enabled`` the legacy title match stays in ``q``. Whatever goes wrong with the embedder, the
    answer is keyword retrieval, never an error.
    """

    embedder: QueryEmbedder
    params: RetrievalParams
    hybrid_enabled: bool

    def plan(self, card_filter: PublicCandidateFilter, locale: str) -> SearchPlan:
        """Return the filter to run and the search mode of its answer."""
        return _ROUTES[card_filter.q is None, self.hybrid_enabled](self, card_filter, locale)

    def retrieval_for(self, query: NormalisedQuery) -> Retrieval:
        """Return the keyword retrieval when the embedder gives no vector, else the hybrid retrieval."""
        vector = self.embedder.embed(query)
        if vector is None:
            return KeywordRetrieval(query, self.params)
        return HybridRetrieval(query, vector, self.params)
