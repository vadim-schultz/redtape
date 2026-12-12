"""Queue the translation of a document's stored summary: one open task per target locale, named by the summary's hash."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.features.translation.domain.priority import first_priority
from app.features.translation.domain.subject import Subject
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.task import TaskRepository

DOCUMENT_CONFIDENCE: Final = 0.0
"""The rank of a document summary: it has no confidence of its own, so it ranks behind every scored first translation."""


class DocumentEnqueuer:
    """Queue the summary translation of a document into the target locales."""

    def __init__(self, session: Session, locales: Sequence[str] | None = None) -> None:
        """Bind the enqueuer to ``session`` and the target ``locales`` (the configured ones by default)."""
        self._locales = tuple(settings.translation_target_locale_codes if locales is None else locales)
        self._source = DocumentSourceRepository(session)
        self._tasks = TaskRepository(session)

    def enqueue_document(self, document_id: UUID) -> int:
        """Queue every target locale of the stored summary of ``document_id``; return how many tasks changed.

        A document with no stored summary has no unit, so nothing is queued for it.
        """
        unit = self._source.summary_units([document_id]).get(document_id)
        if unit is None:
            return 0
        subject = Subject.of_document(document_id)
        priority = first_priority(DOCUMENT_CONFIDENCE)
        return sum(
            self._tasks.upsert_subject_pending(subject, locale, unit.source_hash, priority) for locale in self._locales
        )
