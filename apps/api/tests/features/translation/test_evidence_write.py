"""Evidence write path: a German evidence text is queued per target locale unless its translation is stored (L4b, D-8)."""

from __future__ import annotations

from app.features.translation.domain.source_hash import evidence_key
from app.models.translation import EvidenceTranslation, SubjectKind, TranslationTask
from sqlalchemy import select
from sqlalchemy.orm import Session

from translation_support import configured_locales, enqueuer

GERMAN_TEXT = "Bitte Ausweis mitbringen"
OTHER_TEXT = "Nur mit Nachweis"


def _evidence_tasks(session: Session) -> list[TranslationTask]:
    """Return the translation tasks of the evidence subject, by locale."""
    stmt = (
        select(TranslationTask)
        .where(TranslationTask.subject_kind == SubjectKind.EVIDENCE)
        .order_by(TranslationTask.locale)
    )
    return list(session.scalars(stmt))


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
