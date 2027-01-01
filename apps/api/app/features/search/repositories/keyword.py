"""The keyword leg: full-text rank over the rows of the request locale and German, plus the legacy title match."""

from __future__ import annotations

from typing import Final

from sqlalchemy import Select, case, func, or_, select

from app.features.discovery.repositories.candidate_filter import title_matches
from app.features.search.domain.legs import CANDIDATE_ID, ranked_leg
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery
from app.features.search.repositories.text_scores import OWNER, SCORE, TextColumns, text_scores
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.models.search import CandidateSearchText as Text

TITLE_BONUS: Final = 1.0
"""Added to the rank of a candidate whose title contains the query, so exact titles never fall behind a text match."""

CANDIDATE_TEXT: Final = TextColumns(Text.locale, Text.tsv_native, Text.tsv_simple, Text.candidate_id)
"""The candidate search text columns that the text scores read."""


def _hits(query: NormalisedQuery, scope: Select | None) -> Select:
    """Return ``(candidate_id, score)`` of every candidate with a text match or a title match, within ``scope``."""
    scores = text_scores(query, CANDIDATE_TEXT)
    title = title_matches(query.text)
    score = func.coalesce(scores.c[SCORE], 0.0) + case((title, TITLE_BONUS), else_=0.0)
    hits = (
        select(Candidate.id.label(CANDIDATE_ID), score.label("score"))
        .outerjoin(scores, scores.c[OWNER] == Candidate.id)
        .where(or_(scores.c[OWNER].is_not(None), title))
    )
    return hits if scope is None else hits.where(Candidate.id.in_(scope))


def keyword_leg(query: NormalisedQuery, params: RetrievalParams, scope: Select | None) -> Select:
    """Return the ranked top ``params.top_n`` candidates matching ``query``, within ``scope`` when it is given."""
    hits = _hits(query, scope).subquery()
    best = select(hits).order_by(hits.c.score.desc(), hits.c[CANDIDATE_ID]).limit(params.top_n).subquery()
    return ranked_leg(best, (best.c.score.desc(), best.c[CANDIDATE_ID]), None)
