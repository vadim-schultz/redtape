"""The vector leg of a registry item search: nearest item vectors of the current text, in every locale (D4b).

A vector counts only while its ``text_hash`` is the content hash of the item's search text in the same locale, so a
changed name or description stops matching until the item is embedded again.
"""

from __future__ import annotations

from sqlalchemy import Select, and_, func, select
from sqlalchemy.sql.expression import Subquery

from app.features.search.domain.legs import CANDIDATE_ID, ranked_leg
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query_embedder import QueryVector
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE
from app.models.search import DocumentEmbedding, DocumentSearchText

ROWS_PER_ITEM = len(TS_CONFIG_BY_LOCALE)
"""An item has at most one row per locale, so this many rows yield ``top_n`` item ids."""


def _nearest(vector: QueryVector, params: RetrievalParams) -> Subquery:
    """Return the nearest current vector rows ``(item id, dist)``: the shape pgvector needs for an HNSW scan."""
    distance = DocumentEmbedding.embedding.cosine_distance(list(vector))
    current = and_(
        DocumentSearchText.document_id == DocumentEmbedding.document_id,
        DocumentSearchText.locale == DocumentEmbedding.locale,
        DocumentSearchText.content_hash == DocumentEmbedding.text_hash,
    )
    rows = (
        select(DocumentEmbedding.document_id.label(CANDIDATE_ID), distance.label("dist"))
        .join(DocumentSearchText, current)
        .where(DocumentEmbedding.model == params.model)
    )
    return rows.order_by(distance).limit(ROWS_PER_ITEM * params.top_n).subquery()


def _best_rows(nearest: Subquery, params: RetrievalParams) -> Subquery:
    """Return the closest row of each item within the cut-off, nearest first, at most ``params.top_n``."""
    closest = func.min(nearest.c.dist)
    best = select(nearest.c[CANDIDATE_ID], closest.label("dist")).group_by(nearest.c[CANDIDATE_ID])
    within = best.having(closest <= 1.0 - params.min_similarity).order_by("dist", nearest.c[CANDIDATE_ID])
    return within.limit(params.top_n).subquery()


def item_vector_leg(vector: QueryVector, params: RetrievalParams) -> Select:
    """Return the ranked top ``params.top_n`` registry items whose current vector is similar enough to ``vector``."""
    top = _best_rows(_nearest(vector, params), params)
    return ranked_leg(top, (top.c.dist, top.c[CANDIDATE_ID]), 1.0 - top.c.dist)
