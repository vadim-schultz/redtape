"""Reads and writes of the document translation index, and of the stored summary text it describes."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.features.documents.services.promotion import DESCRIPTION_KIND, put_text_map
from app.features.translation.domain.translation_index import IndexState
from app.models.document import Document
from app.models.translation import DocumentTranslation, TranslationSource
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore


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

    def write_description(
        self, *, object_store: ObjectStore | None, document_id: UUID, locale: str, description: str
    ) -> bool:
        """Set ``description_i18n[locale]`` and point the document at the blob of the whole map; return whether it exists.

        The other locales stay as they are. The document row is locked until the transaction ends, so two writers
        cannot merge into the same map. The blob is put before the columns change, so a failed put leaves the row as it was.
        """
        document = self._locked_document(document_id)
        if document is None:
            return False
        texts = {**(document.description_i18n or {}), locale: description}
        pointer = put_text_map(StaticContentStore(object_store), DESCRIPTION_KIND, document_id, texts)
        document.description_i18n = texts
        document.set_description_pointer(pointer)
        self._session.flush()
        return True

    def _locked_document(self, document_id: UUID) -> Document | None:
        """Return the document with its row locked until the transaction ends, or ``None`` when there is none.

        The session flushes first, because autoflush is off and the read below would discard pending changes to the row.
        """
        self._session.flush()
        stmt = (
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self._session.scalars(stmt).first()
