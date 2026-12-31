"""Writes to the translation task tables that enqueueing needs: idempotent upserts of pending tasks and retirement."""

from __future__ import annotations

from collections.abc import Collection
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.features.search.domain.task_states import OPEN_TASK_PREDICATE
from app.features.translation.domain.subject import OpenKey, Subject
from app.models.search import WorkTaskStatus
from app.models.snapshot_translation import SnapshotTranslationTask
from app.models.translation import TranslationTask


class TaskRepository(SessionRepository):
    """Queue and unqueue translation tasks."""

    def _upsert_open_pending(
        self,
        model: type[TranslationTask] | type[SnapshotTranslationTask],
        key: OpenKey,
        source_hash: str,
        priority: int,
    ) -> bool:
        """Insert the pending row of ``key``, or move its open pending row to ``source_hash`` and ``priority``."""
        insert = pg_insert(model).values(**key.values, source_hash=source_hash, priority=priority)
        upsert = insert.on_conflict_do_update(
            index_elements=list(key.conflict),
            index_where=key.predicate,
            set_={
                "source_hash": insert.excluded.source_hash,
                "priority": insert.excluded.priority,
                "updated_at": func.now(),
            },
            where=and_(
                model.status == WorkTaskStatus.PENDING,
                or_(model.source_hash != source_hash, model.priority != priority),
            ),
        )
        return self._session.execute(upsert.returning(model.id)).first() is not None

    def upsert_pending(self, candidate_id: UUID, locale: str, source_hash: str, priority: int) -> bool:
        """Queue the unit, or move an open pending task to ``source_hash`` and ``priority``; ``True`` when a row changed.

        A claimed task and a pending task that is already up to date are left untouched, so a repeat changes nothing.
        """
        return self.upsert_subject_pending(Subject.of_candidate(candidate_id), locale, source_hash, priority)

    def upsert_subject_pending(self, subject: Subject, locale: str, source_hash: str, priority: int) -> bool:
        """Queue the unit of ``subject`` in ``locale``, or move its open pending task; ``True`` when a row changed."""
        return self._upsert_open_pending(TranslationTask, subject.open_key(locale), source_hash, priority)

    def upsert_snapshot_pending(self, key: tuple[UUID, str], source_hash: str, priority: int) -> bool:
        """Queue the snapshot of ``key`` (catalogue row, locale), or move its open pending task; ``True`` if a row changed.

        A claimed task is left alone. A completed task is not an open one, so the upsert never touches it: new work is
        a separate pending row, and whether new work is needed at all is decided by the caller.
        """
        catalogue_service_id, locale = key
        open_key = OpenKey(
            {"catalogue_service_id": catalogue_service_id, "locale": locale},
            ("catalogue_service_id", "locale"),
            OPEN_TASK_PREDICATE,
        )
        return self._upsert_open_pending(SnapshotTranslationTask, open_key, source_hash, priority)

    def retire_pending(self, slots: Collection[tuple[UUID, str]]) -> None:
        """Delete the pending tasks of ``(candidate, locale)`` pairs that need no work, at any priority."""
        if slots:
            self._retire_pending(tuple_(TranslationTask.candidate_id, TranslationTask.locale).in_(list(slots)))

    def retire_document_pending(self, settled: Collection[tuple[UUID, str, str]]) -> None:
        """Delete the pending tasks of ``(document, locale, source_hash)`` triples whose stored translation is current.

        The hash is part of the key. An enqueue judges one hash settled, and a task that a newer summary queued at
        another hash is not settled by that judgement, so it stays.
        """
        if settled:
            columns = (TranslationTask.document_id, TranslationTask.locale, TranslationTask.source_hash)
            self._retire_pending(tuple_(*columns).in_(list(settled)))

    def failed_document_locales(self, document_id: UUID, source_hash: str) -> set[str]:
        """Return the locales whose task of ``document_id`` failed at ``source_hash``: a failed task is not queued again."""
        stmt = select(TranslationTask.locale).where(
            TranslationTask.document_id == document_id,
            TranslationTask.source_hash == source_hash,
            TranslationTask.status == WorkTaskStatus.FAILED,
        )
        return set(self._session.scalars(stmt))

    def failed_evidence_pairs(self, keys: Collection[str]) -> set[tuple[str, str]]:
        """Return the ``(text_sha256, locale)`` pairs of ``keys`` whose evidence task failed at that hash."""
        stmt = select(TranslationTask.evidence_sha256, TranslationTask.locale).where(
            TranslationTask.evidence_sha256.in_(keys), TranslationTask.status == WorkTaskStatus.FAILED
        )
        return {(key, locale) for key, locale in self._session.execute(stmt).tuples() if key is not None}

    def _retire_pending(self, match: ColumnElement[bool]) -> None:
        """Delete the pending tasks that ``match`` selects, leaving claimed tasks to their workers."""
        self._session.execute(delete(TranslationTask).where(match, TranslationTask.status == WorkTaskStatus.PENDING))
