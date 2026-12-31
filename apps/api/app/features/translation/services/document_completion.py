"""Completing a document unit: the ordered checks, then the text writes of its origin and the index row."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.documents.services.promotion import store_description_texts
from app.features.documents.services.static_text import StaticTextReader
from app.features.search.domain.clock import Clock
from app.features.search.services.task_settle import complete_task
from app.features.translation.domain.checks import Facts, first_refusal
from app.features.translation.domain.subject import Subject
from app.features.translation.domain.text import CleanText, clean
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.document_translation import DocumentTranslationRepository
from app.features.translation.services.document_enqueue import DocumentEnqueuer
from app.features.translation.services.refusal import settle_refusal
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.models.translation import TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import ObjectStore

TextWriter = Callable[[Document, str, CleanText], None]
"""Store the cleaned texts of a document in one locale: the locked document, the locale and the texts."""


class DocumentCompletion:
    """Store the translations a worker posts for document units; discard stale ones and refuse invalid ones."""

    def __init__(self, session: Session, clock: Clock, object_store: ObjectStore | None) -> None:
        """Bind the completion to ``session``, ``clock`` and the ``object_store`` that holds the description blobs."""
        self._session = session
        self._clock = clock
        self._object_store = object_store
        self._texts = StaticTextReader(object_store)
        self._source = DocumentSourceRepository(session, self._texts)
        self._index = DocumentTranslationRepository(session)
        self._writers: Mapping[DocumentOrigin, TextWriter] = {DocumentOrigin.REGISTRY: self._write_item}

    def complete(self, task: TranslationTask, item: TranslationCompleteItem) -> TranslationItemResult:
        """Store the posted text of the document unit ``task`` names, or settle the task as the checks decide."""
        facts = self._facts(task, item)
        refusal = first_refusal(facts)
        if refusal is None:
            return self._store(facts)
        return settle_refusal(task, refusal, self._clock, lambda: self._requeue(task))

    def _facts(self, task: TranslationTask, item: TranslationCompleteItem) -> Facts:
        document_id = Subject.of_task(task).row_id
        unit = self._source.document_units([document_id]).get(document_id)
        existing = self._index.locked_row(document_id, task.locale)
        return Facts(task, item, unit.source_hash if unit else None, existing)

    def _store(self, facts: Facts) -> TranslationItemResult:
        task, item = facts.task, facts.item
        document_id = Subject.of_task(task).row_id
        self._write_texts(document_id, task.locale, clean(item))
        self._index.upsert_row(document_id, task.locale, item.source_hash, item.engine, item.model)
        complete_task(task)
        return TranslationItemResult(task_id=task.id, outcome=TranslationOutcome.STORED)

    def write_description(self, document_id: UUID, locale: str, description: str) -> bool:
        """Set ``locale`` in the description map and point the document at the blob of the whole map; return whether it exists.

        The map is read through the pointer, so the other locales stay as they are. The document row is locked until the
        transaction ends, so two writers cannot merge into the same map. The blob is put before the columns change, so a
        failed put leaves the row as it was.
        """
        document = self._index.locked_document(document_id)
        if document is None:
            return False
        self._write_description_of(document, locale, description)
        return True

    def _write_texts(self, document_id: UUID, locale: str, text: CleanText) -> None:
        """Store the texts through the writer of the document's origin; a row that is gone keeps nothing."""
        document = self._index.locked_document(document_id)
        if document is not None:
            self._writers.get(document.origin, self._write_summary)(document, locale, text)

    def _write_summary(self, document: Document, locale: str, text: CleanText) -> None:
        """Store the description of a resolved document; its title is not translated, so it stays as it is."""
        self._write_description_of(document, locale, text.description)

    def _write_item(self, document: Document, locale: str, text: CleanText) -> None:
        """Store the name of a registry item, and its description when the posted one is not empty."""
        if text.description:
            self._write_description_of(document, locale, text.description)
        document.title_i18n = {**(document.title_i18n or {}), locale: text.title}

    def _write_description_of(self, document: Document, locale: str, description: str) -> None:
        """Set ``locale`` in the description map of the locked ``document``, through its blob, and flush the row."""
        texts = {**self._texts.description_of(document), locale: description}
        store_description_texts(self._object_store, document, texts)
        self._session.flush()

    def _requeue(self, task: TranslationTask) -> None:
        self._session.flush()
        DocumentEnqueuer(self._session, object_store=self._object_store).enqueue_document(Subject.of_task(task).row_id)
