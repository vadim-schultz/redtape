"""The translation task queue: claim, fail, release and summary over ``translation_task``."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from functools import partial
from uuid import UUID

from sqlalchemy import ColumnElement
from sqlalchemy.orm import Session

from app.config import settings
from app.features.discovery.domain.task_retry import FailureKind
from app.features.search.domain.clock import Clock, utc_now
from app.features.search.repositories.leased_queue import LeasedQueue
from app.features.search.services.leased_settle import fail_owned, release_owned
from app.features.search.services.task_settle import fail_task
from app.features.translation.domain.priority import PriorityRange
from app.features.translation.domain.subject import Subject, SubjectKey
from app.features.translation.domain.unit import TranslationUnit
from app.features.translation.repositories.document_source import DocumentSourceRepository
from app.features.translation.repositories.source import SourceRepository
from app.features.translation.repositories.translation import TranslationRepository
from app.features.translation.services.units import CandidateUnits
from app.models.translation import SubjectKind, TranslationTask
from app.schema.translation.machine import (
    ClaimedTranslationTask,
    TranslationClaimResponse,
    TranslationFailRequest,
    TranslationFailResponse,
    TranslationReleaseResponse,
    TranslationSummaryResponse,
)
from app.shared.object_store import ObjectStore

SOURCE_MISSING = "german source missing"


def _units_by_row(
    reader: Callable[[Sequence[UUID]], dict[UUID, TranslationUnit]], subjects: Sequence[Subject]
) -> dict[SubjectKey, TranslationUnit]:
    """Return the units ``reader`` finds for the row ids of ``subjects``, keyed by the subject key, which is the row id."""
    units = reader([subject.row_id for subject in subjects])
    return {row_id: unit for row_id, unit in units.items()}


def _band_clauses(band: PriorityRange) -> tuple[ColumnElement[bool], ...]:
    """Return the predicates that keep a claim inside ``band``."""
    lower = TranslationTask.priority >= band.minimum
    if band.maximum is None:
        return (lower,)
    return (lower, TranslationTask.priority <= band.maximum)


def _evidence_units(subjects: Sequence[Subject]) -> dict[SubjectKey, TranslationUnit]:
    """Return the unit of each evidence subject: its German text, keyed by the text's SHA-256."""
    return {subject.key: TranslationUnit.of_evidence(subject.text) for subject in subjects}


def _claim_item(task: TranslationTask, unit: TranslationUnit) -> ClaimedTranslationTask:
    """Return the claim item for ``task``; the task takes the hash of the unit it serves."""
    task.source_hash = unit.source_hash
    assert task.lease_expires_at is not None
    return ClaimedTranslationTask(
        task_id=task.id,
        candidate_id=task.candidate_id,
        document_id=task.document_id,
        evidence_sha256=task.evidence_sha256,
        locale=task.locale,
        title=unit.title,
        description=unit.description,
        source_hash=unit.source_hash,
        lease_expires_at=task.lease_expires_at,
    )


class TranslationQueue:
    """Lease translation tasks to a machine key and settle them when the worker gives up or hands them back."""

    def __init__(self, session: Session, clock: Clock = utc_now, *, object_store: ObjectStore | None) -> None:
        """Bind the queue to ``session``, ``clock`` for the current time and ``object_store`` for the bundles of the units."""
        self._leased = LeasedQueue(session, TranslationTask)
        self._units = CandidateUnits(SourceRepository(session), object_store)
        self._documents = DocumentSourceRepository(session)
        self._index = TranslationRepository(session)
        self._clock = clock

    def claim(self, api_key_id: UUID, limit: int, band: PriorityRange | None = None) -> TranslationClaimResponse:
        """Lease up to ``limit`` ready tasks of the target locales inside ``band``, best candidates first, with their unit.

        Without ``band`` every target-locale task is eligible. A task whose candidate has lost its German title is
        failed, not served.

        Tasks are claimed in order: phase, priority, candidate (grouping), created_at, id.
        This ensures breadth-first coverage (phase 1) followed by depth-first (phase 2).
        """
        now = self._clock()
        targets = (TranslationTask.locale.in_(settings.translation_target_locale_codes),)
        clauses = (*targets, *_band_clauses(band or PriorityRange()))
        tasks = self._leased.claim(
            api_key_id,
            now,
            limit,
            clauses,
            grouping=(TranslationTask.candidate_id,),
            phase_field=TranslationTask.phase,
        )
        units = self._units_of(tasks)
        return TranslationClaimResponse(items=[item for task in tasks if (item := self._serve(task, units, now))])

    def fail(self, api_key_id: UUID, request: TranslationFailRequest) -> TranslationFailResponse:
        """Record the worker's failure of a task it holds; raise :exc:`TaskNotOwnedError` for any other task."""
        kind = FailureKind.RETRYABLE if request.retryable else FailureKind.PERMANENT
        task = fail_owned(self._leased, api_key_id, request.task_id, request.error, kind, self._clock())
        return TranslationFailResponse(task_id=task.id, status=task.status, last_error=request.error)

    def release(self, api_key_id: UUID, task_ids: list[UUID], reason: str) -> TranslationReleaseResponse:
        """Hand back every listed task the key holds without consuming an attempt; report the rest as skipped."""
        released, skipped = release_owned(self._leased, api_key_id, task_ids, reason)
        return TranslationReleaseResponse(released=released, skipped=skipped)

    def summary(self) -> TranslationSummaryResponse:
        """Count the queue and the store per target locale without leasing anything."""
        return TranslationSummaryResponse(
            locales=self._index.summary(settings.translation_target_locale_codes, self._clock())
        )

    def _units_of(self, tasks: Sequence[TranslationTask]) -> dict[SubjectKey, TranslationUnit]:
        """Return the unit of each subject of ``tasks``: candidates and documents from their rows, evidence from its text."""
        readers: dict[SubjectKind, Callable[[Sequence[Subject]], dict[SubjectKey, TranslationUnit]]] = {
            SubjectKind.CANDIDATE: partial(_units_by_row, self._units.units_for),
            SubjectKind.DOCUMENT: partial(_units_by_row, self._documents.summary_units),
            SubjectKind.EVIDENCE: _evidence_units,
        }
        return {
            key: unit
            for kind, subjects in Subject.by_kind(tasks).items()
            for key, unit in readers[kind](subjects).items()
        }

    def _serve(
        self, task: TranslationTask, units: dict[SubjectKey, TranslationUnit], now: datetime
    ) -> ClaimedTranslationTask | None:
        unit = units.get(Subject.of_task(task).key)
        if unit is None:
            fail_task(task, SOURCE_MISSING, FailureKind.PERMANENT, now)
            return None
        return _claim_item(task, unit)
