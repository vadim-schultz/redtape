"""Hash-aware, idempotent enqueue of translation tasks, one per target locale that lacks a current translation."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.features.translation.domain.plan import Classification, EnqueueTotals, Slot, slots_for
from app.features.translation.domain.priority import first_priority, retranslation_priority
from app.features.translation.domain.source_hash import evidence_key
from app.features.translation.domain.subject import Subject
from app.features.translation.repositories.source import SourceRepository, get_phases_for_candidates
from app.features.translation.repositories.task import TaskRepository
from app.features.translation.repositories.translation import EvidenceTranslationRepository, TranslationRepository
from app.features.translation.services.snapshot_enqueue import SnapshotEnqueuer, SnapshotPageReads
from app.features.translation.services.units import CandidateUnits
from app.shared.object_store import ObjectStore

UPGRADE_SWEEP_LIMIT: Final = 200
"""Most tail rows one upgrade sweep queues; a sweep is bounded like a backfill, and the next run takes the rest."""
EVIDENCE_CONFIDENCE: Final = 0.0
"""The rank of an evidence text: it has no confidence of its own, so it ranks behind every scored first translation."""
EVIDENCE_PRIORITY: Final = first_priority(EVIDENCE_CONFIDENCE)
"""The claim priority of a new evidence translation, the same first-translation band as a document summary."""


class TranslationEnqueuer:
    """Queue the translations a candidate's card unit needs; a repeat with nothing changed writes nothing."""

    def __init__(
        self,
        session: Session,
        locales: Sequence[str] | None = None,
        *,
        pages: SnapshotPageReads,
        object_store: ObjectStore | None,
    ) -> None:
        """Bind the enqueuer to ``session``, the target ``locales`` (the configured ones by default), ``pages`` and the bundles in ``object_store``."""
        self._session = session
        self._locales = tuple(settings.translation_target_locale_codes if locales is None else locales)
        self._source = SourceRepository(session)
        self._units = CandidateUnits(self._source, object_store)
        self._index = TranslationRepository(session)
        self._evidence = EvidenceTranslationRepository(session)
        self._tasks = TaskRepository(session)
        self._snapshots = SnapshotEnqueuer(session, self._locales, pages=pages)

    def enqueue_evidence(self, texts: Sequence[str]) -> int:
        """Queue each distinct German evidence text for each target locale that stores no translation of it.

        Return how many tasks changed. A text is keyed by the SHA-256 of its German text, so a stored translation never
        goes stale and a repeat with nothing new writes nothing.
        """
        german = {evidence_key(text): text for text in texts}
        stored = self._evidence.stored_locales(list(german), self._locales)
        return sum(
            self._tasks.upsert_subject_pending(Subject.of_evidence(text), locale, key, EVIDENCE_PRIORITY)
            for key, text in german.items()
            for locale in self._locales
            if (key, locale) not in stored
        )

    def enqueue_many(self, candidate_ids: Sequence[UUID], pages: Sequence[UUID] = ()) -> EnqueueTotals:
        """Queue every missing or stale translation of ``candidate_ids`` and report what each slot needed.

        ``pages`` are the procedure pages the same mentions cite; each one queues its snapshot translations (see
        :class:`SnapshotEnqueuer`). A pending task takes the new hash and priority; a claimed task is left alone, because
        its result will be discarded as stale and the task re-queued when it is settled. A human translation is never
        queued over.
        """
        self._snapshots.enqueue_pages(pages)
        if not self._locales:
            return EnqueueTotals()
        units = self._units.units_for(candidate_ids)
        rows = self._index.index_states(candidate_ids, self._locales)
        slots = slots_for(candidate_ids, self._locales, units, rows)
        self._tasks.retire_pending([slot.key for slot in slots if slot.kind in _SETTLED])
        totals = EnqueueTotals(counts=Counter(slot.kind for slot in slots))
        totals.enqueued = self._queue([slot for slot in slots if slot.kind in _NEEDS_WORK])
        return totals

    def enqueue_upgrades(self, now: datetime, limit: int = UPGRADE_SWEEP_LIMIT) -> int:
        """Queue an Azure upgrade for up to ``limit`` tail rows of the target locales; return how many were queued.

        A tail row is a machine translation the tail engine wrote. Nothing is queued while an Azure task is ready, so
        upgrades run on idle Azure capacity. A human row is never queued, and an open task keeps its priority.
        """
        return self._tasks.queue_upgrades(self._locales, now, limit)

    def _queue(self, work: Sequence[Slot]) -> int:
        candidate_ids = list(dict.fromkeys(slot.candidate_id for slot in work))
        confidences = self._source.confidences_for(candidate_ids)
        phases = get_phases_for_candidates(self._session, candidate_ids)
        return sum(self._upsert(slot, confidences[slot.candidate_id], phases[slot.candidate_id]) for slot in work)

    def _upsert(self, slot: Slot, confidence: float, phase: int) -> bool:
        assert slot.source_hash is not None
        priority = _PRIORITY[slot.kind](confidence, phase)
        return self._tasks.upsert_pending(slot.candidate_id, slot.locale, slot.source_hash, priority)


_NEEDS_WORK = frozenset({Classification.MISSING, Classification.STALE})
_SETTLED = frozenset({Classification.CURRENT, Classification.HUMAN})
_PRIORITY: Mapping[Classification, Callable[[float, int], int]] = {
    Classification.MISSING: first_priority,
    Classification.STALE: retranslation_priority,
}
