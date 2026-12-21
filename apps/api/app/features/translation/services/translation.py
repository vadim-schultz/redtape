"""Completing translation tasks: ownership, the ordered checks, then the object write and the index row."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.search.domain.clock import Clock, utc_now
from app.features.search.repositories.leased_queue import LeasedQueue
from app.features.search.services.task_settle import complete_task, release_task
from app.features.translation.adapters.deferred import AfterCommitDeletes
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.checks import EVIDENCE_CHECKS, Facts, first_refusal
from app.features.translation.domain.events import StoredSubscriber
from app.features.translation.domain.source_hash import evidence_key
from app.features.translation.domain.subject import Subject
from app.features.translation.domain.text import clean, clean_evidence
from app.features.translation.domain.translation_payload import StoredObject, TranslationPayload
from app.features.translation.repositories.source import SourceRepository
from app.features.translation.repositories.translation import EvidenceTranslationRepository, TranslationRepository
from app.features.translation.services.document_completion import DocumentCompletion
from app.features.translation.services.enqueue import TranslationEnqueuer
from app.features.translation.services.events import TranslationStoredEvents
from app.features.translation.services.refusal import settle_refusal
from app.features.translation.services.snapshot_enqueue import SnapshotPageReads
from app.features.translation.services.units import CandidateUnits
from app.models.translation import CandidateTranslation, SubjectKind, TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import ObjectStore, ObjectStoreError

NOT_OWNED = "task is not claimed by this key"

Handler = Callable[[TranslationTask, TranslationCompleteItem], TranslationItemResult]

_T = TypeVar("_T")


def _result(task_id: UUID, outcome: TranslationOutcome, reason: str | None = None) -> TranslationItemResult:
    return TranslationItemResult(task_id=task_id, outcome=outcome, reason=reason)


@dataclass(frozen=True)
class _TextWrite:
    """A translated text that passed its checks: its task, its payload and the index row it replaces."""

    task: TranslationTask
    payload: TranslationPayload
    existing: CandidateTranslation | None


class TranslationCompletion:
    """Settle the translations a worker posts: store the current ones, discard stale ones and refuse invalid ones."""

    def __init__(
        self,
        session: Session,
        store: ObjectStore | None,
        clock: Clock = utc_now,
        subscribers: Sequence[StoredSubscriber] = (),
        *,
        pages: SnapshotPageReads,
    ) -> None:
        """Bind the completion to ``session``, the object ``store`` (``None`` when not configured) and ``pages``."""
        self._session = session
        self._store = store
        self._clock = clock
        self._pages = pages
        self._leased = LeasedQueue(session, TranslationTask)
        self._index = TranslationRepository(session)
        self._evidence = EvidenceTranslationRepository(session)
        self._units = CandidateUnits(SourceRepository(session), store)
        self._events = TranslationStoredEvents(session, subscribers)
        self._replaced = AfterCommitDeletes(session, store)
        self._documents = DocumentCompletion(session, clock, store)
        self._by_kind: dict[SubjectKind, Handler] = {
            SubjectKind.CANDIDATE: self._complete_candidate,
            SubjectKind.DOCUMENT: self._documents.complete,
            SubjectKind.EVIDENCE: self._complete_evidence,
        }

    def complete(self, api_key_id: UUID, items: Sequence[TranslationCompleteItem]) -> list[TranslationItemResult]:
        """Return one result per item, in order; one item that is stale or invalid never affects the others."""
        results = [self._complete_one(api_key_id, item) for item in items]
        self._session.flush()
        return results

    def _complete_one(self, api_key_id: UUID, item: TranslationCompleteItem) -> TranslationItemResult:
        self._index.share_lock_subject_of(item.task_id)
        task = self._leased.owned(item.task_id, api_key_id)
        if task is None:
            return _result(item.task_id, TranslationOutcome.REJECTED, NOT_OWNED)
        return self._by_kind[Subject.of_task(task).kind](task, item)

    def _complete_candidate(self, task: TranslationTask, item: TranslationCompleteItem) -> TranslationItemResult:
        candidate_id = Subject.of_task(task).row_id
        existing = self._index.locked_row(candidate_id, task.locale)
        return self._hand_back_on_store_error(
            task,
            lambda: self._current_hash(candidate_id),
            lambda current: self._settle_candidate(Facts(task, item, current, existing), existing),
        )

    def _settle_candidate(self, facts: Facts, existing: CandidateTranslation | None) -> TranslationItemResult:
        """Check the posted item against the current unit, then store it, refuse it or requeue it."""
        refusal = first_refusal(facts)
        if refusal is None:
            return self._store_text(facts, existing)
        return settle_refusal(facts.task, refusal, self._clock, lambda: self._requeue(facts.task))

    def _complete_evidence(self, task: TranslationTask, item: TranslationCompleteItem) -> TranslationItemResult:
        """Store the translation of an evidence text, or refuse it when its hash is not the hash of the stored German text."""
        facts = Facts(task, item, evidence_key(Subject.of_task(task).text), None)
        refusal = first_refusal(facts, EVIDENCE_CHECKS)
        if refusal is None:
            return self._store_evidence(task, item)
        return settle_refusal(task, refusal, self._clock)

    def _store_evidence(self, task: TranslationTask, item: TranslationCompleteItem) -> TranslationItemResult:
        """Write the evidence row of the task's text and locale, then complete the task."""
        assert task.evidence_sha256 is not None
        self._evidence.upsert(task.evidence_sha256, task.locale, clean_evidence(item))
        complete_task(task)
        return _result(task.id, TranslationOutcome.STORED)

    def _current_hash(self, candidate_id: UUID) -> str | None:
        unit = self._units.units_for([candidate_id]).get(candidate_id)
        return unit.source_hash if unit else None

    def _requeue(self, task: TranslationTask) -> None:
        self._session.flush()
        TranslationEnqueuer(self._session, [task.locale], pages=self._pages, object_store=self._store).enqueue_many(
            [Subject.of_task(task).row_id]
        )

    def _store_text(self, facts: Facts, existing: CandidateTranslation | None) -> TranslationItemResult:
        write = _TextWrite(facts.task, self._payload(facts), existing)
        return self._hand_back_on_store_error(
            write.task,
            lambda: TranslationStore(self._store).write(Subject.of_task(write.task).row_id, write.payload),
            lambda stored: self._finish_text(write, stored),
        )

    def _finish_text(self, write: _TextWrite, stored: StoredObject) -> TranslationItemResult:
        """Move the index row to the stored object and complete the task."""
        self._move_index_row(write, stored)
        return _result(write.task.id, TranslationOutcome.STORED)

    def _hand_back_on_store_error(
        self,
        task: TranslationTask,
        read: Callable[[], _T],
        then: Callable[[_T], TranslationItemResult],
    ) -> TranslationItemResult:
        """Run ``read`` against the store, then ``then`` with its value; an object-store error hands the task back.

        ``then`` runs outside the guard, so a hand-back never follows a database write (D-24).
        """
        try:
            value = read()
        except ObjectStoreError as err:
            return self._hand_back(task, err)
        return then(value)

    def _hand_back(self, task: TranslationTask, err: ObjectStoreError) -> TranslationItemResult:
        """Return the task to the queue without consuming an attempt: the store, not the text, stopped the work."""
        release_task(task, str(err))
        return _result(task.id, TranslationOutcome.UNAVAILABLE, str(err))

    def _move_index_row(self, write: _TextWrite, stored: StoredObject) -> None:
        candidate_id = Subject.of_task(write.task).row_id
        replaced_key = write.existing.storage_key if write.existing else None
        self._index.upsert_row(candidate_id, write.payload, stored, write.existing)
        complete_task(write.task)
        self._events.publish(candidate_id, write.task.locale, write.payload)
        if replaced_key is not None and replaced_key != stored.key:
            self._replaced.add(replaced_key)

    def _payload(self, facts: Facts) -> TranslationPayload:
        text = clean(facts.item)
        return TranslationPayload(
            locale=facts.task.locale,
            title=text.title,
            description=text.description,
            source_hash=facts.item.source_hash,
            source=TranslationSource.MT,
            engine=facts.item.engine,
            model=facts.item.model,
        )
