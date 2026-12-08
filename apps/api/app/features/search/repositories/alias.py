"""The alias leg: the members of live documents whose alias matches the query, ranked by the alias match."""

from __future__ import annotations

from typing import Final

from sqlalchemy import Select, cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG

from app.features.search.domain.legs import CANDIDATE_ID, ranked_leg
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query import NormalisedQuery
from app.models.document import Document
from app.models.resolution import DocumentAlias, DocumentMember

_CONFIG: Final = "simple"
"""Text-search configuration of the alias leg: an alias is a name in any language, so no stemming applies."""


def _matching_members(query: NormalisedQuery) -> Select:
    """Return ``(candidate_id, score)``: the best alias rank of each member whose live document has a matching alias."""
    alias = func.to_tsvector(cast(_CONFIG, REGCONFIG), DocumentAlias.normalized_text)
    needle = func.websearch_to_tsquery(cast(_CONFIG, REGCONFIG), func.unaccent(query.text))
    score = func.ts_rank_cd(alias, needle)
    return (
        select(DocumentMember.candidate_id.label(CANDIDATE_ID), func.max(score).label("score"))
        .select_from(DocumentAlias)
        .join(Document, Document.id == DocumentAlias.document_id)
        .join(DocumentMember, DocumentMember.document_id == DocumentAlias.document_id)
        .where(Document.merged_into_id.is_(None), alias.op("@@")(needle))
        .group_by(DocumentMember.candidate_id)
    )


def alias_leg(query: NormalisedQuery, params: RetrievalParams) -> Select:
    """Return the ranked top ``params.top_n`` members whose document has an alias that matches ``query``."""
    hits = _matching_members(query).subquery()
    best = select(hits).order_by(hits.c.score.desc(), hits.c[CANDIDATE_ID]).limit(params.top_n).subquery()
    return ranked_leg(best, (best.c.score.desc(), best.c[CANDIDATE_ID]), None)
