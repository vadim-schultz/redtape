"""A translation-stored subscriber that cannot write fails the request; any other subscriber failure is logged (D-24)."""

from __future__ import annotations

import logging
from uuid import UUID

import pytest
from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.search.services.translation_subscriber import refresh_search_text_on_stored
from app.features.translation.domain.events import StoredSubscriber
from app.features.translation.domain.translation_payload import TranslationPayload
from app.features.translation.services.events import TranslationStoredEvents
from app.features.translation.services.translation import TranslationCompletion
from app.models.api_key import ApiKey
from app.models.search import CandidateSearchText, WorkTaskStatus
from app.models.translation import CandidateTranslation, TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult
from app.shared.object_store import InMemoryObjectStore, ObjectStore, ObjectStoreError, ObjectStoreUnavailableError
from sqlalchemy import select
from sqlalchemy.orm import Session

from search_support import BundleServingStore, blob_text
from translation_support import NOW, claimed_by, complete_item, make_key, queued_task, unit_candidate

PAYLOAD_TITLE = "Child benefit application"


class _RefusingWriteStore(InMemoryObjectStore):
    """A store whose writes fail with the error it is built with, as a refused or failed R2 write does."""

    def __init__(self, error: type[ObjectStoreError]) -> None:
        """Remember the ``error`` every write raises."""
        super().__init__()
        self._error = error

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Refuse the write."""
        raise self._error("Object store refused the write")


def _payload() -> TranslationPayload:
    """Return a stored English translation of the candidate."""
    return TranslationPayload(
        locale="en",
        title=PAYLOAD_TITLE,
        description="Please bring your ID",
        source_hash="stored-hash",
        source=TranslationSource.MT,
        engine="llm",
        model="qwen",
    )


def _claimed(session: Session) -> tuple[UUID, TranslationTask, ApiKey]:
    """Queue an English task for a candidate, claim it and commit the setup."""
    candidate, task = queued_task(session, "en")
    key = make_key(session)
    claimed_by(session, task, key)
    session.commit()
    return candidate.id, task, key


def _search_text(session: Session, candidate_id: UUID, locale: str, store: ObjectStore | None = None) -> str | None:
    """Return the search text of ``locale`` from its blob in ``store``, or ``None`` when the row does not exist (S14)."""
    session.flush()
    session.expire_all()
    row = session.get(CandidateSearchText, (candidate_id, locale))
    return None if row is None else blob_text(row, store)


def _complete(
    session: Session,
    key: ApiKey,
    item: TranslationCompleteItem,
    store: ObjectStore,
    subscribers: tuple[StoredSubscriber, ...],
) -> list[TranslationItemResult]:
    """Complete ``item`` for ``key`` with ``subscribers``, as the worker route does, without committing."""
    completion = TranslationCompletion(
        session, store, clock=lambda: NOW, subscribers=subscribers, pages=ProcedurePageReads.for_session(session)
    )
    return completion.complete(key.id, [item])


def test_subscriber_write_succeeds_and_the_search_row_is_current(db_session: Session) -> None:
    candidate = unit_candidate(db_session)
    store = InMemoryObjectStore()
    subscriber = refresh_search_text_on_stored(db_session, store)

    TranslationStoredEvents(db_session, (subscriber,)).publish(candidate.id, "en", _payload())

    text = _search_text(db_session, candidate.id, "en", store)
    assert text is not None
    assert PAYLOAD_TITLE in text


@pytest.mark.parametrize("error", [ObjectStoreUnavailableError, ObjectStoreError])
def test_subscriber_store_failure_fails_the_request_and_stores_nothing(
    db_session: Session, error: type[ObjectStoreError]
) -> None:
    candidate_id, task, key = _claimed(db_session)
    subscriber = refresh_search_text_on_stored(db_session, _RefusingWriteStore(error))

    with pytest.raises(error):
        _complete(db_session, key, complete_item(task, db_session), BundleServingStore(), (subscriber,))
    db_session.rollback()

    assert db_session.scalars(select(CandidateTranslation)).all() == []
    assert _search_text(db_session, candidate_id, "en") is None
    assert task.status is WorkTaskStatus.CLAIMED


def test_a_subscriber_failure_other_than_a_store_error_is_logged_and_rolled_back(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    candidate = unit_candidate(db_session)
    calls: list[str] = []

    def failing(candidate_id: UUID, locale: str, payload: TranslationPayload) -> None:
        refresh_search_text_on_stored(db_session, InMemoryObjectStore())(candidate_id, locale, payload)
        raise RuntimeError("search index is unavailable")

    def recording(candidate_id: UUID, locale: str, payload: TranslationPayload) -> None:
        calls.append(locale)

    with caplog.at_level(logging.ERROR):
        TranslationStoredEvents(db_session, (failing, recording)).publish(candidate.id, "en", _payload())

    assert "translation-stored subscriber failed" in caplog.text
    assert calls == ["en"]
    assert _search_text(db_session, candidate.id, "en") is None
