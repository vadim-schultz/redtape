"""Reads and writes of the document translation index, and of the stored summary text it describes."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.features.translation.domain.translation_index import IndexState
from app.models.document import Document
from app.models.translation import DocumentTranslation, TranslationSource


class DocumentTranslationRepository(SessionRepository):
    """Read the index rows of document translations, write them, and write the translated text."""

    def index_states(self, document_ids: Sequence[UUID], locales: Sequence[str]) -> dict[tuple[UUID, str], IndexState]:
        """Return the hash and provenance of every stored translation of ``document_ids`` in ``locales``."""
        row = DocumentTranslation
        stmt = select(row.document_id, row.locale, row.source_hash, row.source).where(
            row.document_id.in_(document_ids), row.locale.in_(locales)
        )
        return {(r.document_id, r.locale): IndexState(r.source_hash, r.source) for r in self._session.execute(stmt)}

    def locked_row(self, document_id: UUID, locale: str) -> DocumentTranslation | None:
        """Return the index row of ``(document, locale)`` and lock it, or ``None`` when there is none."""
        stmt = (
            select(DocumentTranslation)
            .where(DocumentTranslation.document_id == document_id, DocumentTranslation.locale == locale)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self._session.scalars(stmt).first()

    def upsert_row(self, document_id: UUID, locale: str, source_hash: str, engine: str, model: str | None) -> None:
        """Set the index row of ``(document, locale)`` to a machine translation made from ``source_hash``."""
        insert = pg_insert(DocumentTranslation).values(
            document_id=document_id,
            locale=locale,
            source_hash=source_hash,
            source=TranslationSource.MT,
            engine=engine,
            model=model,
        )
        upsert = insert.on_conflict_do_update(
            index_elements=[DocumentTranslation.document_id, DocumentTranslation.locale],
            set_={
                "source_hash": insert.excluded.source_hash,
                "source": insert.excluded.source,
                "engine": insert.excluded.engine,
                "model": insert.excluded.model,
                "updated_at": func.now(),
            },
        )
        self._session.execute(upsert)

    def write_description(self, document_id: UUID, locale: str, description: str) -> None:
        """Set ``description_i18n[locale]`` of the document to ``description``; the other locales stay as they are."""
        stmt = (
            update(Document)
            .where(Document.id == document_id)
            .values(description_i18n=Document.description_i18n.concat(func.jsonb_build_object(locale, description)))
        )
        self._session.execute(stmt)
