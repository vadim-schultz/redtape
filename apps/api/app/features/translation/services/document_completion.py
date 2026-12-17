"""Completing a document unit: the ordered checks, then the description write and the index row."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.features.search.domain.clock import Clock
from app.features.search.services.task_settle import complete_task
from app.features.translation.domain.checks import Facts, first_refusal
from app.features.translation.domain.subject import Subject
from app.features.translation.domain.text import clean
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.document_translation import DocumentTranslationRepository
from app.features.translation.services.document_enqueue import DocumentEnqueuer
from app.features.translation.services.refusal import settle_refusal
from app.models.translation import TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import ObjectStore


class DocumentCompletion:
    """Store the translations a worker posts for document units; discard stale ones and refuse invalid ones."""

    def __init__(self, session: Session, clock: Clock, object_store: ObjectStore | None) -> None:
        """Bind the completion to ``session``, ``clock`` and the ``object_store`` that holds the description blobs."""
        self._session = session
        self._clock = clock
        self._object_store = object_store
        self._source = DocumentSourceRepository(session)
        self._index = DocumentTranslationRepository(session)

    def complete(self, task: TranslationTask, item: TranslationCompleteItem) -> TranslationItemResult:
        """Store the posted text of the document unit ``task`` names, or settle the task as the checks decide."""
        facts = self._facts(task, item)
        refusal = first_refusal(facts)
        if refusal is None:
            return self._store(facts)
        return settle_refusal(task, refusal, self._clock, lambda: self._requeue(task))

    def _facts(self, task: TranslationTask, item: TranslationCompleteItem) -> Facts:
        document_id = Subject.of_task(task).row_id
        unit = self._source.summary_units([document_id]).get(document_id)
        existing = self._index.locked_row(document_id, task.locale)
        return Facts(task, item, unit.source_hash if unit else None, existing)

    def _store(self, facts: Facts) -> TranslationItemResult:
        task, item = facts.task, facts.item
        document_id = Subject.of_task(task).row_id
        self._index.write_description(
            object_store=self._object_store,
            document_id=document_id,
            locale=task.locale,
            description=clean(item).description,
        )
        self._index.upsert_row(document_id, task.locale, item.source_hash, item.engine, item.model)
        complete_task(task)
        return TranslationItemResult(task_id=task.id, outcome=TranslationOutcome.STORED)

    def _requeue(self, task: TranslationTask) -> None:
        self._session.flush()
        DocumentEnqueuer(self._session).enqueue_document(Subject.of_task(task).row_id)
