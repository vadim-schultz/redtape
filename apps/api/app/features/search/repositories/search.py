"""Reads and writes of the search text: candidate inputs, the upsert with tsvectors and keyset pages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple, TypedDict
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import ColumnElement, Float, cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql.dml import ReturningInsert

from app.features.discovery.domain.excerpt_bundle import BundledMention, bundle_pointer, mention_key
from app.features.discovery.repositories.base import SessionRepository
from app.features.search.domain.text import TS_CONFIG_BY_LOCALE, BuiltText
from app.models.discovery import DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.models.search import CandidateSearchText as SearchText
from app.shared.static_content import StaticContentPointer


@dataclass(frozen=True, slots=True)
class LengthStats:
    """How many search texts a locale has and how long the median and the 95th percentile are, in characters."""

    rows: int
    p50: int
    p95: int


class SearchTextBlob(BaseModel):
    """The JSON object a search text is stored as in R2; the text is its only field."""

    text: str


def _vector(config: str, text: str) -> ColumnElement[str]:
    """Return the SQL that builds the tsvector of ``text`` for the text-search ``config``, accents removed."""
    return func.to_tsvector(cast(config, REGCONFIG), func.unaccent(text))


class PointerColumns(TypedDict):
    """The three blob pointer columns of a search row; all ``None`` for a row written before the pointer existed."""

    text_storage_key: str | None
    text_content_sha256: str | None
    text_size_bytes: int | None


def _pointer_values(pointer: StaticContentPointer | None) -> PointerColumns:
    """Return the three pointer columns; ``None`` leaves them NULL, as rows written before S5 are."""
    if pointer is None:
        return {"text_storage_key": None, "text_content_sha256": None, "text_size_bytes": None}
    return {
        "text_storage_key": pointer.storage_key,
        "text_content_sha256": pointer.content_sha256,
        "text_size_bytes": pointer.size_bytes,
    }


def _upsert_statement(
    candidate_id: UUID, built: BuiltText, pointer: StaticContentPointer | None
) -> ReturningInsert[tuple[UUID]]:
    """Return the insert that updates the row only when its content hash differs, and returns the id it wrote."""
    values = {
        "text": built.text,
        "tsv_native": _vector(TS_CONFIG_BY_LOCALE[built.locale], built.text),
        "tsv_simple": _vector("simple", built.text),
        "content_hash": built.content_hash,
        **_pointer_values(pointer),
    }
    insert = pg_insert(SearchText).values(candidate_id=candidate_id, locale=built.locale, **values)
    return insert.on_conflict_do_update(
        index_elements=[SearchText.candidate_id, SearchText.locale],
        set_={**values, "updated_at": func.now()},
        where=SearchText.content_hash != built.content_hash,
    ).returning(SearchText.candidate_id)


class MentionBundle(NamedTuple):
    """One mention's id and score, and the slot of its excerpt in its candidate's bundle."""

    id: UUID
    score: float | None
    bundled: BundledMention


class SearchTextRepository(SessionRepository):
    """Read candidate inputs and write ``candidate_search_text`` rows."""

    def candidate_titles(self, candidate_id: UUID) -> dict[str, str] | None:
        """Return the title map of the candidate, or ``None`` when it does not exist."""
        stmt = select(DiscoveryDocumentCandidate.title_i18n).where(DiscoveryDocumentCandidate.id == candidate_id)
        return self._session.scalar(stmt)

    def mention_bundles(self, candidate_id: UUID) -> list[MentionBundle]:
        """Return every mention of the candidate with its score and the slot of its excerpt in the candidate's bundle."""
        mention, candidate = DiscoveryCandidateMention, DiscoveryDocumentCandidate
        stmt = (
            select(
                mention.id,
                mention.direct_category_confidence,
                mention.catalogue_service_id,
                mention.role,
                mention.source_field,
                candidate.excerpt_bundle_storage_key,
                candidate.excerpt_bundle_sha256,
                candidate.excerpt_bundle_size_bytes,
            )
            .join(candidate, candidate.id == mention.candidate_id)
            .where(mention.candidate_id == candidate_id)
        )
        return [
            MentionBundle(
                row.id,
                row.direct_category_confidence,
                BundledMention(
                    bundle_pointer(
                        row.excerpt_bundle_storage_key, row.excerpt_bundle_sha256, row.excerpt_bundle_size_bytes
                    ),
                    mention_key(row.catalogue_service_id, row.role, row.source_field),
                ),
            )
            for row in self._session.execute(stmt).all()
        ]

    def stored_hash(self, candidate_id: UUID, locale: str) -> str | None:
        """Return the content hash stored for the candidate's ``locale`` text, or ``None`` when there is no row."""
        stmt = select(SearchText.content_hash).where(
            SearchText.candidate_id == candidate_id, SearchText.locale == locale
        )
        return self._session.scalar(stmt)

    def upsert_search_text(
        self, candidate_id: UUID, built: BuiltText, pointer: StaticContentPointer | None = None
    ) -> bool:
        """Write the row, its tsvectors and its blob pointer; return ``False`` when the hash is unchanged.

        ``pointer=None`` writes the text alone, which is how rows looked before the blob pointer existed.
        """
        return self._session.execute(_upsert_statement(candidate_id, built, pointer)).first() is not None

    def candidate_ids_after(self, after: UUID | None, limit: int) -> list[UUID]:
        """Return up to ``limit`` candidate ids greater than ``after``, ascending (keyset page)."""
        stmt = select(DiscoveryDocumentCandidate.id).order_by(DiscoveryDocumentCandidate.id).limit(limit)
        if after is not None:
            stmt = stmt.where(DiscoveryDocumentCandidate.id > after)
        return list(self._session.scalars(stmt))

    def text_length_stats(self, locale: str) -> LengthStats:
        """Return the row count and the p50 and p95 text length of ``locale``."""
        length = cast(func.length(SearchText.text), Float)
        stmt = select(
            func.count(),
            func.percentile_cont(0.5).within_group(length),
            func.percentile_cont(0.95).within_group(length),
        ).where(SearchText.locale == locale)
        rows, p50, p95 = self._session.execute(stmt).one()
        return LengthStats(rows, round(p50 or 0), round(p95 or 0))
