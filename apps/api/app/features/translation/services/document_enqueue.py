"""Queue the translation of a document's stored summary: one open task per target locale that lacks a current one."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Final
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.features.documents.services.static_text import StaticTextReader
from app.features.translation.domain.plan import Classification, classify
from app.features.translation.domain.priority import first_priority, retranslation_priority
from app.features.translation.domain.subject import Subject
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.document_translation import DocumentTranslationRepository
from app.features.translation.repositories.task import TaskRepository
from app.shared.object_store import ObjectStore

DOCUMENT_CONFIDENCE: Final = 0.0
"""The rank of a document summary: it has no confidence of its own, so it ranks behind every scored first translation."""
_NEEDS_WORK: Final = frozenset({Classification.MISSING, Classification.STALE})
_PRIORITY: Final[Mapping[Classification, Callable[[float], int]]] = {
    Classification.MISSING: first_priority,
    Classification.STALE: retranslation_priority,
}


class DocumentEnqueuer:
    """Queue the summary translation of a document into the target locales; a repeat with nothing changed writes nothing."""

    def __init__(
        self, session: Session, locales: Sequence[str] | None = None, *, object_store: ObjectStore | None = None
    ) -> None:
        """Bind the enqueuer to ``session``, the target ``locales`` (the configured ones by default) and the blob store."""
        self._locales = tuple(settings.translation_target_locale_codes if locales is None else locales)
        self._source = DocumentSourceRepository(session, StaticTextReader(object_store))
        self._index = DocumentTranslationRepository(session)
        self._tasks = TaskRepository(session)

    def enqueue_document(self, document_id: UUID) -> int:
        """Queue every target locale of the stored summary of ``document_id`` that lacks a current translation.

        Return how many tasks changed. A document with no stored summary has no unit, so nothing is queued. A locale
        whose stored translation matches the summary hash, or that a human wrote, keeps no pending task.
        """
        unit = self._source.document_units([document_id]).get(document_id)
        if unit is None:
            return 0
        kinds = self._kinds(document_id, unit.source_hash)
        self._retire_settled(document_id, unit.source_hash, kinds)
        return self._queue_needed(document_id, unit.source_hash, kinds)

    def _kinds(self, document_id: UUID, source_hash: str) -> dict[str, Classification]:
        """Return what each target locale of the document needs, given the summary's ``source_hash``."""
        states = self._index.index_states([document_id], self._locales)
        return {locale: classify(source_hash, states.get((document_id, locale))) for locale in self._locales}

    def _retire_settled(self, document_id: UUID, source_hash: str, kinds: Mapping[str, Classification]) -> None:
        """Delete the pending tasks at ``source_hash`` of the locales that need no work."""
        settled = [(document_id, locale, source_hash) for locale, kind in kinds.items() if kind not in _NEEDS_WORK]
        self._tasks.retire_document_pending(settled)

    def _queue_needed(self, document_id: UUID, source_hash: str, kinds: Mapping[str, Classification]) -> int:
        """Queue the locales that need work, at the priority of their state, except those whose task failed at this hash."""
        subject = Subject.of_document(document_id)
        failed = self._tasks.failed_document_locales(document_id, source_hash)
        return sum(
            self._tasks.upsert_subject_pending(subject, locale, source_hash, _PRIORITY[kind](DOCUMENT_CONFIDENCE))
            for locale, kind in kinds.items()
            if kind in _NEEDS_WORK and locale not in failed
        )
