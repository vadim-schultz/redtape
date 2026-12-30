"""Fail-closed writes on an R2 outage: the search refresh (D-22, D-23) and translation completion (D-24)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NoReturn
from uuid import UUID

import pytest
from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.search.domain.results import RefreshStatus
from app.features.search.services.search import SearchTextService
from app.features.search.services.translation_subscriber import refresh_search_text_on_stored
from app.features.translation.domain.translation_payload import TranslationPayload
from app.features.translation.services.enqueue import TranslationEnqueuer
from app.features.translation.services.translation import TranslationCompletion
from app.models.api_key import ApiKey
from app.models.discovery import DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.models.search import CANONICAL_LOCALE, CandidateSearchText, WorkTaskStatus
from app.models.translation import CandidateTranslation, TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import (
    InMemoryObjectStore,
    ObjectStore,
    ObjectStoreError,
    ObjectStoreUnavailableError,
)
from app.shared.object_store import provider as object_store_provider
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from excerpt_bundle_support import write_bundle
from search_support import BundleServingStore, blob_text, search_store
from snapshot_machine_support import index_row, queue_page
from snapshot_machine_support import task_rows as snapshot_task_rows
from test_discovery_candidates_api import MENTIONS_URL
from test_discovery_candidates_api import _item as _mention_item
from test_discovery_machine_api import _issue_key, client  # noqa: F401, F811
from test_snapshot_machine_api import _claim, _headers, api, translated_item  # noqa: F401
from test_snapshot_machine_api import _complete as _complete_snapshot
from test_translation_machine_api import (
    StoreSlot,
    slot,  # noqa: F401
)
from translation_support import NOW, claimed_by, complete_item, make_key, queued_task, task_rows, unit_candidate

EXCERPT = "Bitte bringen Sie Ihren Personalausweis mit."
NEW_TITLE = "Geänderter Antrag"
PAYLOAD_TITLE = "Child benefit application"


class _RefusingReadStore(InMemoryObjectStore):
    """A store that accepts writes and refuses every read, as an R2 read outage does."""

    def get(self, key: str) -> bytes:
        """Refuse the read."""
        raise ObjectStoreUnavailableError("Object store refused the read")


class _RefusingWriteStore(InMemoryObjectStore):
    """A store that refuses every write, as a capped or unreachable R2 does."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Refuse the write."""
        raise ObjectStoreUnavailableError("Object store refused the write")


class _FailingWriteStore(InMemoryObjectStore):
    """A store whose write fails with an object-store error that is not the unavailable type."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Fail the write with a plain object-store error."""
        raise ObjectStoreError("Object store failed the write")


def _refuse_requeue(self: TranslationEnqueuer, candidate_ids: Sequence[UUID], pages: Sequence[UUID] = ()) -> NoReturn:
    """Refuse the requeue read, as an R2 read outage does."""
    raise ObjectStoreUnavailableError("Object store refused the requeue read")


def _serve(monkeypatch: pytest.MonkeyPatch, served: ObjectStore) -> None:
    """Serve ``served`` to the discovery routes, as the provider does."""
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: served)


def _post_mentions(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    return client.post(MENTIONS_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _bundled_candidate(session: Session, store: ObjectStore, excerpt: str = EXCERPT) -> DiscoveryDocumentCandidate:
    """Add a candidate whose one mention carries ``excerpt``, and write its bundle to ``store``."""
    candidate = unit_candidate(session, excerpt=excerpt)
    write_bundle(store, session, candidate)
    return candidate


def _row(
    session: Session, store: InMemoryObjectStore, candidate_id: UUID, locale: str = CANONICAL_LOCALE
) -> tuple[str, str]:
    """Return the text, read from its blob, and the hash of the search row, read past the session cache."""
    session.flush()
    session.expire_all()
    row = session.get(CandidateSearchText, (candidate_id, locale))
    assert row is not None
    return blob_text(row, store), row.content_hash


def _mention_count(session: Session) -> int:
    """Return how many mention rows the session sees."""
    return session.scalar(select(func.count()).select_from(DiscoveryCandidateMention)) or 0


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


def _claimed_bundled_task(session: Session) -> tuple[DiscoveryDocumentCandidate, TranslationTask, ApiKey]:
    """Queue an English task for a candidate whose bundle is in the shared store, and claim it."""
    candidate, task = queued_task(session, "en")
    write_bundle(search_store(), session, candidate)
    key = make_key(session)
    claimed_by(session, task, key)
    return candidate, task, key


def _complete(
    session: Session, key: ApiKey, item: TranslationCompleteItem, store: ObjectStore
) -> list[TranslationItemResult]:
    """Complete ``item`` for ``key`` over ``store``, as the worker route does."""
    completion = TranslationCompletion(session, store, clock=lambda: NOW, pages=ProcedurePageReads.for_session(session))
    return completion.complete(key.id, [item])


def test_refresh_writes_the_row_with_its_excerpt_when_r2_is_up(db_session: Session) -> None:
    store = InMemoryObjectStore()
    candidate = _bundled_candidate(db_session, store)

    result = SearchTextService.for_session(db_session, store).refresh(candidate.id)

    text, _ = _row(db_session, store, candidate.id)
    assert result.status is RefreshStatus.WRITTEN
    assert EXCERPT in text
    assert SearchTextService.for_session(db_session, store).refresh(candidate.id).status is RefreshStatus.UNCHANGED


def test_refresh_fails_closed_and_keeps_the_row_when_r2_is_down(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = InMemoryObjectStore()
    candidate = _bundled_candidate(db_session, store)
    SearchTextService.for_session(db_session, store).refresh(candidate.id)
    before = _row(db_session, store, candidate.id)
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    candidate.title_i18n = {"de": NEW_TITLE}
    db_session.commit()

    with pytest.raises(ObjectStoreUnavailableError):
        SearchTextService.for_session(db_session, _RefusingReadStore()).refresh(candidate.id)
    assert _row(db_session, store, candidate.id) == before

    _serve(monkeypatch, _RefusingReadStore())
    mentions_before = _mention_count(db_session)
    response = _post_mentions(client, key, _mention_item(catalogue, excerpt=EXCERPT, source_field="details[9]"))
    db_session.rollback()

    assert response.status_code == 503
    assert _mention_count(db_session) == mentions_before


def test_refresh_with_r2_down_raises_and_keeps_the_excerpt_in_the_row(db_session: Session) -> None:
    """Replaces the S6b test that pinned the lenient refresh (D-21): with R2 down the refresh raises (D-22)."""
    store = InMemoryObjectStore()
    candidate = _bundled_candidate(db_session, store)
    SearchTextService.for_session(db_session, store).refresh(candidate.id)
    before = _row(db_session, store, candidate.id)
    assert EXCERPT in before[0]

    with pytest.raises(ObjectStoreUnavailableError):
        SearchTextService.for_session(db_session, _RefusingReadStore()).refresh(candidate.id)

    assert _row(db_session, store, candidate.id) == before


def test_refresh_after_an_outage_writes_the_row_once_r2_is_back(db_session: Session) -> None:
    store = InMemoryObjectStore()
    candidate = _bundled_candidate(db_session, store)
    SearchTextService.for_session(db_session, store).refresh(candidate.id)
    candidate.title_i18n = {"de": NEW_TITLE}
    db_session.flush()
    with pytest.raises(ObjectStoreUnavailableError):
        SearchTextService.for_session(db_session, _RefusingReadStore()).refresh(candidate.id)

    result = SearchTextService.for_session(db_session, store).refresh(candidate.id)

    text, _ = _row(db_session, store, candidate.id)
    assert result.status is RefreshStatus.WRITTEN
    assert NEW_TITLE in text
    assert EXCERPT in text


def test_the_stored_subscriber_refreshes_the_stored_locale_when_r2_is_up(db_session: Session) -> None:
    candidate = unit_candidate(db_session)

    store = InMemoryObjectStore()
    refresh_search_text_on_stored(db_session, store)(candidate.id, "en", _payload())

    text, _ = _row(db_session, store, candidate.id, "en")
    assert PAYLOAD_TITLE in text


def test_the_stored_subscriber_propagates_a_refused_write_and_keeps_the_locale_row(db_session: Session) -> None:
    candidate = unit_candidate(db_session)
    subscriber = refresh_search_text_on_stored(db_session, _RefusingWriteStore())

    with pytest.raises(ObjectStoreUnavailableError):
        subscriber(candidate.id, "en", _payload())

    db_session.flush()
    assert db_session.get(CandidateSearchText, (candidate.id, "en")) is None


def test_completion_finishes_the_task_when_the_bundle_reads(db_session: Session) -> None:
    _, task, key = _claimed_bundled_task(db_session)

    (result,) = _complete(db_session, key, complete_item(task, db_session), BundleServingStore())

    assert result.outcome is TranslationOutcome.STORED
    assert task.status is WorkTaskStatus.COMPLETED


def test_completion_hands_back_on_a_missing_bundle_object(db_session: Session) -> None:
    _, task, key = _claimed_bundled_task(db_session)
    item = complete_item(task, db_session)

    (result,) = _complete(db_session, key, item, InMemoryObjectStore())

    assert result.outcome is TranslationOutcome.UNAVAILABLE
    assert db_session.scalars(select(CandidateTranslation)).all() == []
    assert (task.status, task.attempt_count, task.claimed_by_api_key_id) == (WorkTaskStatus.PENDING, 0, None)


def test_a_stale_item_whose_requeue_read_fails_leaves_no_partial_state(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A requeue read after the completion raises out of the batch; the request's rollback undoes the completion."""
    candidate, task, key = _claimed_bundled_task(db_session)
    item = complete_item(task, db_session)
    db_session.commit()
    candidate.title_i18n = {"de": NEW_TITLE}
    db_session.flush()
    monkeypatch.setattr(TranslationEnqueuer, "enqueue_many", _refuse_requeue)

    with pytest.raises(ObjectStoreUnavailableError):
        _complete(db_session, key, item, BundleServingStore())
    db_session.rollback()

    assert task.status is WorkTaskStatus.CLAIMED
    assert len(task_rows(db_session)) == 1
    assert db_session.scalars(select(CandidateTranslation)).all() == []


def test_snapshot_completion_hands_back_on_a_store_error_that_is_not_unavailable(
    api: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    slot: StoreSlot,  # noqa: F811
) -> None:
    page = queue_page(db_session)
    headers = _headers(db_session)
    (served,) = _claim(api, headers)
    slot.store = _FailingWriteStore()

    (answer,) = _complete_snapshot(api, headers, [translated_item(served)])

    assert answer["outcome"] == "unavailable"
    (task,) = snapshot_task_rows(db_session, page.catalogue.id)
    assert (task.status, task.attempt_count) == (WorkTaskStatus.PENDING, 0)
    assert index_row(db_session, page.catalogue.id) is None
