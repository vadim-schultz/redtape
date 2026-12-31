"""The keyword leg of a registry item search: full-text rank over the item rows, and the title match of any locale (D4b).

An item is its own candidate, so the leg names the item id in the candidate column that fusion reads.
"""

from __future__ import annotations

from typing import Final

from sqlalchemy import Select, case, func, or_, select

from app.features.search.domain.legs import CANDIDATE_ID, ranked_leg
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery
from app.features.search.repositories.keyword import TITLE_BONUS
from app.features.search.repositories.text_scores import OWNER, SCORE, TextColumns, text_scores
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.models.search import DocumentSearchText
from app.shared.i18n_match import title_in_any_locale

ITEM_TEXT: Final = TextColumns(
    DocumentSearchText.locale,
    DocumentSearchText.tsv_native,
    DocumentSearchText.tsv_simple,
    DocumentSearchText.document_id,
)
"""The registry item search text columns that the text scores read."""


def _hits(query: NormalisedQuery) -> Select:
    """Return ``(item id, score)`` of every live registry item with a text match or a title match."""
    scores = text_scores(query, ITEM_TEXT)
    title = title_in_any_locale(Document.title_i18n, query.text)
    score = func.coalesce(scores.c[SCORE], 0.0) + case((title, TITLE_BONUS), else_=0.0)
    return (
        select(Document.id.label(CANDIDATE_ID), score.label("score"))
        .outerjoin(scores, scores.c[OWNER] == Document.id)
        .where(
            Document.origin == DocumentOrigin.REGISTRY,
            Document.merged_into_id.is_(None),
            or_(scores.c[OWNER].is_not(None), title),
        )
    )


def item_keyword_leg(query: NormalisedQuery, params: RetrievalParams) -> Select:
    """Return the ranked top ``params.top_n`` registry items matching ``query``."""
    hits = _hits(query).subquery()
    best = select(hits).order_by(hits.c.score.desc(), hits.c[CANDIDATE_ID]).limit(params.top_n).subquery()
    return ranked_leg(best, (best.c.score.desc(), best.c[CANDIDATE_ID]), None)
