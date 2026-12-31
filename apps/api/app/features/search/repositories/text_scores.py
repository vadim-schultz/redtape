"""The full-text scores of a search: the best rank of each owner over its text rows that match, in any locale."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Final

from sqlalchemy import ColumnElement, case, cast, func, or_, select, true
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.orm import InstrumentedAttribute, QueryableAttribute
from sqlalchemy.sql.expression import Subquery

from app.features.search.domain.query import NormalisedQuery
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE
from app.models.search import CANONICAL_LOCALE

OWNER: Final = "owner_id"
"""Column of a text score that names the owner of the matching rows (a candidate or a registry item)."""
SCORE: Final = "score"
"""Column of a text score that holds the best rank of the owner."""


@dataclass(frozen=True, slots=True)
class TextColumns:
    """The columns of one search text table that a text score reads: locale, the two vectors and the owner."""

    locale: InstrumentedAttribute[str]
    native: InstrumentedAttribute[str]
    simple: InstrumentedAttribute[str]
    owner: InstrumentedAttribute[uuid.UUID]


@dataclass(frozen=True, slots=True)
class _Reading:
    """One way to read a text row: the rows it applies to, their vector and the query parsed for it."""

    applies: ColumnElement[bool]
    vector: QueryableAttribute[str]
    query: ColumnElement[str]

    @property
    def matches(self) -> ColumnElement[bool]:
        """The row is in scope for this reading and its vector matches the query."""
        return self.applies & self.vector.op("@@")(self.query)

    @property
    def rank(self) -> ColumnElement[float]:
        """The cover-density rank of the row for this reading, ``0`` for a row it does not apply to."""
        return case((self.applies, func.ts_rank_cd(self.vector, self.query)), else_=0.0)


def _tsquery(config: str, text: str) -> ColumnElement[str]:
    """Return the accent-free web-search tsquery of ``text`` under text-search configuration ``config``."""
    return func.websearch_to_tsquery(cast(config, REGCONFIG), func.unaccent(text))


def _readings(query: NormalisedQuery, columns: TextColumns) -> list[_Reading]:
    """Return the readings: the locale's own configuration, German on the German row, ``simple`` on every row."""
    native = _Reading(
        columns.locale == query.locale,
        columns.native,
        _tsquery(TS_CONFIG_BY_LOCALE.get(query.locale, "simple"), query.text),
    )
    german = _Reading(columns.locale == CANONICAL_LOCALE, columns.native, _tsquery("german", query.text))
    simple = _Reading(true(), columns.simple, _tsquery("simple", query.text))
    return [native, simple] if query.locale == CANONICAL_LOCALE else [native, german, simple]


def text_scores(query: NormalisedQuery, columns: TextColumns) -> Subquery:
    """Return the subquery ``(OWNER, SCORE)``: the best rank of each owner over its matching rows of the query's locales."""
    readings = _readings(query, columns)
    best = func.greatest(*(reading.rank for reading in readings)).label(SCORE)
    rows = columns.locale.in_({query.locale, CANONICAL_LOCALE})
    stmt = select(columns.owner.label(OWNER), func.max(best).label(SCORE)).where(
        rows, or_(*(reading.matches for reading in readings))
    )
    return stmt.group_by(columns.owner).subquery()
