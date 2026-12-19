"""Evidence write path: a German evidence text is queued per target locale and its translation is written by the drain (L4b, D-8)."""

from __future__ import annotations

from uuid import UUID

from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.translation.domain.source_hash import evidence_key
from app.features.translation.services.queue import TranslationQueue
from app.features.translation.services.translation import TranslationCompletion
from app.models.translation import EvidenceTranslation, SubjectKind, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationOutcome
from app.shared.object_store import InMemoryObjectStore
from sqlalchemy import select
from sqlalchemy.orm import Session

from embedding_support import NOW, make_key
from search_support import search_store
from translation_support import configured_locales, enqueuer

GERMAN_TEXT = "Bitte Ausweis mitbringen"
OTHER_TEXT = "Nur mit Nachweis"
HASH_MISMATCH = "source hash does not match the german text"


def _evidence_tasks(session: Session) -> list[TranslationTask]:
    """Return the translation tasks of the evidence subject, by locale."""
    stmt = (
        select(TranslationTask)
        .where(TranslationTask.subject_kind == SubjectKind.EVIDENCE)
        .order_by(TranslationTask.locale)
    )
    return list(session.scalars(stmt))


def _translated(locale: str) -> str:
    """Return the text a worker posts for ``locale`` in these tests."""
    return f"Evidenz-Übersetzung ({locale})"


def _item(task_id: UUID, source_hash: str, locale: str) -> TranslationCompleteItem:
    """Return the item a worker posts for an evidence task: no title, the translated text as the description."""
    return TranslationCompleteItem(
        task_id=task_id,
        source_hash=source_hash,
        title="",
        description=_translated(locale),
        engine="llm",
        model="qwen",
    )


def _completion(session: Session) -> TranslationCompletion:
    """Return the completion a worker posts to, bound to ``session`` and an in-memory object store."""
    return TranslationCompletion(
        session, InMemoryObjectStore(), clock=lambda: NOW, pages=ProcedurePageReads.for_session(session)
    )


def _stored_rows(session: Session) -> dict[str, str]:
    """Return the stored translation of :data:`GERMAN_TEXT`, by locale."""
    stmt = select(EvidenceTranslation).where(EvidenceTranslation.text_sha256 == evidence_key(GERMAN_TEXT))
    return {row.locale: row.text for row in session.scalars(stmt)}


def test_new_evidence_text_enqueues_one_unit_per_target_locale(db_session: Session) -> None:
    """Happy path: a German evidence text with no stored translation queues one task for each target locale.

    Each task is keyed by the SHA-256 of the German text, not by a row id.
    """
    locales = configured_locales()

    enqueued = enqueuer(db_session, locales).enqueue_evidence([GERMAN_TEXT])

    tasks = _evidence_tasks(db_session)
    assert enqueued == len(locales)
    assert sorted(task.locale for task in tasks) == sorted(locales)
    assert {task.evidence_sha256 for task in tasks} == {evidence_key(GERMAN_TEXT)}


def test_stored_evidence_text_enqueues_nothing(db_session: Session) -> None:
    """Negative path: a German text whose translation is stored for every target locale queues no task.

    The positive anchor is a second text with no stored translation: it queues one task per locale, so the empty result
    for the stored text is not a silent failure of the enqueue.
    """
    locales = configured_locales()
    for locale in locales:
        db_session.add(EvidenceTranslation(text_sha256=evidence_key(GERMAN_TEXT), locale=locale, text="stored"))
    db_session.flush()
    enqueue = enqueuer(db_session, locales)

    assert enqueue.enqueue_evidence([GERMAN_TEXT]) == 0
    assert _evidence_tasks(db_session) == []
    assert enqueue.enqueue_evidence([OTHER_TEXT]) == len(locales)


def test_drain_writes_evidence_translation_for_the_text_and_locale(db_session: Session) -> None:
    """Happy path: a drained evidence unit writes one row, keyed by the text's hash and the locale, with the translation."""
    locales = configured_locales()
    enqueuer(db_session, locales).enqueue_evidence([GERMAN_TEXT])
    key = make_key(db_session)
    claimed = TranslationQueue(db_session, clock=lambda: NOW, object_store=search_store()).claim(key.id, 50).items
    assert len(claimed) == len(locales)

    results = _completion(db_session).complete(
        key.id, [_item(task.task_id, task.source_hash, task.locale) for task in claimed]
    )

    assert {result.outcome for result in results} == {TranslationOutcome.STORED}
    assert _stored_rows(db_session) == {task.locale: _translated(task.locale) for task in claimed}


def test_completion_with_a_mismatched_text_hash_writes_nothing(db_session: Session) -> None:
    """Negative path: a completion whose hash is not the hash of the stored German text writes no row and reports a rejection.

    The positive anchor is the first locale, posted at the right hash: it is stored, so the rejected second locale is not
    a silent failure of the completion.
    """
    locales = configured_locales()
    enqueuer(db_session, locales).enqueue_evidence([GERMAN_TEXT])
    key = make_key(db_session)
    claimed = TranslationQueue(db_session, clock=lambda: NOW, object_store=search_store()).claim(key.id, 50).items
    assert len(claimed) == len(locales)
    good, bad = claimed[0], claimed[1]

    results = _completion(db_session).complete(
        key.id,
        [_item(good.task_id, good.source_hash, good.locale), _item(bad.task_id, "0" * 64, bad.locale)],
    )

    assert [(result.task_id, result.outcome, result.reason) for result in results] == [
        (good.task_id, TranslationOutcome.STORED, None),
        (bad.task_id, TranslationOutcome.REJECTED, HASH_MISMATCH),
    ]
    assert _stored_rows(db_session) == {good.locale: _translated(good.locale)}
