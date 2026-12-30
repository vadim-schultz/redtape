"""The index rows of stored translations: which candidates have one for a locale, and which object holds the text."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import select

from app.features.discovery.repositories.base import SessionRepository
from app.models.translation import CandidateTranslation as Row
from app.models.translation import EvidenceTranslation, TranslationSource
from app.shared.locale import DEFAULT_LOCALE


class TranslationIndexRow(NamedTuple):
    """What a read needs from an index row: provenance, the German hash it was made from, where the text is and the title.

    ``title`` is the translated title (decision D-6, D-37); it is ``None`` until the backfill. The translated description
    is read from the object at ``storage_key``.
    """

    candidate_id: UUID
    locale: str
    source_hash: str
    source: TranslationSource
    engine: str
    storage_key: str
    content_sha256: str
    title: str | None


_COLUMNS = (
    Row.candidate_id,
    Row.locale,
    Row.source_hash,
    Row.source,
    Row.engine,
    Row.storage_key,
    Row.content_sha256,
    Row.title,
)


class TranslationIndexRepository(SessionRepository):
    """Read the translation index of one locale, with the translated card text the row stores."""

    def translations_for(self, candidate_ids: Sequence[UUID], locale: str) -> dict[UUID, TranslationIndexRow]:
        """Return the index row of every id in ``candidate_ids`` that has a translation into exactly ``locale``.

        German is the source, never a translation target: it answers empty without a query.
        """
        if not candidate_ids or locale == DEFAULT_LOCALE:
            return {}
        stmt = select(*_COLUMNS).where(Row.candidate_id.in_(candidate_ids), Row.locale == locale)
        return {found.candidate_id: found for found in map(TranslationIndexRow._make, self._session.execute(stmt))}

    def translation_of(self, candidate_id: UUID, locale: str) -> TranslationIndexRow | None:
        """Return the index row of ``(candidate_id, locale)``, or ``None``; another locale is never substituted."""
        return self.translations_for([candidate_id], locale).get(candidate_id)

    def evidence_translations_for(self, keys: Sequence[str], locale: str) -> dict[str, str]:
        """Return the translation into ``locale`` of each evidence key in ``keys`` that has one, in one query.

        The keys are the SHA-256 digests of German evidence texts. German is the source, so it answers empty without a query.
        """
        if not keys or locale == DEFAULT_LOCALE:
            return {}
        stmt = select(EvidenceTranslation.text_sha256, EvidenceTranslation.text).where(
            EvidenceTranslation.text_sha256.in_(keys), EvidenceTranslation.locale == locale
        )
        return {key: text for key, text in self._session.execute(stmt)}
