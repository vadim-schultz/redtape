"""Replaced translation objects are deleted after the outermost commit only; a savepoint release deletes nothing (D-24)."""

from __future__ import annotations

from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.translation.services.translation import TranslationCompletion
from app.models.api_key import ApiKey
from app.models.translation import CandidateTranslation, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import ObjectStore
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from search_support import BundleServingStore
from translation_support import (
    NOW,
    claimed_by,
    complete_item,
    enqueuer,
    make_key,
    stored_row,
    task_rows,
    unit_candidate,
)

OLD_KEY = "k/old.json"


def _replaceable_task(session: Session) -> tuple[TranslationTask, ApiKey, BundleServingStore]:
    """Commit a stale English translation that points at ``OLD_KEY`` and a claimed task that replaces it."""
    candidate = unit_candidate(session)
    backend = BundleServingStore()
    backend.put(OLD_KEY, b"{}", "application/json")
    stored_row(session, candidate, "en", "old-hash", key=OLD_KEY)
    enqueuer(session, ("en",)).enqueue_many([candidate.id])
    (task,) = task_rows(session)
    key = make_key(session)
    claimed_by(session, task, key)
    session.commit()
    return task, key, backend


def _complete(
    session: Session, key: ApiKey, item: TranslationCompleteItem, store: ObjectStore
) -> list[TranslationItemResult]:
    """Complete ``item`` for ``key`` over ``store``, as the worker route does, without committing."""
    completion = TranslationCompletion(session, store, clock=lambda: NOW, pages=ProcedurePageReads.for_session(session))
    return completion.complete(key.id, [item])


def _rows(session: Session) -> list[CandidateTranslation]:
    """Return the index rows as the database holds them, past the session cache."""
    session.expire_all()
    return list(session.scalars(select(CandidateTranslation)))


def test_sqlalchemy_fires_after_commit_on_a_savepoint_release_with_the_nested_state_open(db_session: Session) -> None:
    """Pin the SQLAlchemy behaviour the deletes guard relies on: a savepoint release fires ``after_commit``."""
    seen: list[bool] = []

    def record(session: Session) -> None:
        seen.append(session.in_nested_transaction())

    event.listen(db_session, "after_commit", record)
    try:
        with db_session.begin_nested():
            pass
        assert seen == [True]
        db_session.commit()
        assert seen == [True, False]
    finally:
        event.remove(db_session, "after_commit", record)


def test_replaced_object_is_deleted_after_the_outer_commit(db_session: Session) -> None:
    task, key, backend = _replaceable_task(db_session)

    (result,) = _complete(db_session, key, complete_item(task, db_session), backend)
    assert result.outcome is TranslationOutcome.STORED
    assert backend.exists(OLD_KEY)

    db_session.commit()

    (row,) = _rows(db_session)
    assert not backend.exists(OLD_KEY)
    assert row.storage_key == backend.stored_keys()[0]


def test_replaced_object_survives_an_outer_rollback_after_a_savepoint_release(db_session: Session) -> None:
    task, key, backend = _replaceable_task(db_session)
    _complete(db_session, key, complete_item(task, db_session), backend)

    with db_session.begin_nested():
        pass
    db_session.rollback()

    assert backend.exists(OLD_KEY)
    (row,) = _rows(db_session)
    assert row.storage_key == OLD_KEY
