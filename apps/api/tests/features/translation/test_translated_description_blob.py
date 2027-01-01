"""The translated description is read from its blob, and the title stays inline (S16, D-37, D-43, D-46)."""

from __future__ import annotations

import logging

import pytest
from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.repositories.source import SourceRepository
from app.features.translation.repositories.translation import TranslationRepository
from app.features.translation.services.translation import TranslationCompletion
from app.features.translation.services.units import CandidateUnits
from app.models.api_key import ApiKey
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.search import WorkTaskStatus
from app.models.translation import CandidateTranslation, TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationItemResult, TranslationOutcome
from app.shared.object_store import InMemoryObjectStore, ObjectStore
from app.shared.object_store.http import MISSING_BLOB_DETAIL
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from search_locale_support import payload
from search_support import BundleServingStore
from translation_read_support import URL, StoreSlot
from translation_support import (
    NOW,
    claimed_by,
    complete_item,
    make_key,
    queued_task,
    stored_row,
    unit_candidate,
    unit_hash,
)

TURKISH_TITLE = "Çocuk parası başvurusu"
TURKISH_DESCRIPTION = "Kimlik getirin"
GERMAN_TITLE = "Kindergeldantrag"
ENGLISH_TITLE = "Child benefit application"
ENGLISH_DESCRIPTION = "Please bring your ID"


@pytest.fixture
def scene(db_session: Session, store_slot: StoreSlot) -> Scene:
    """The rows of one test; their bundles and translation objects go to the store the routes read."""
    return Scene(db_session, store_slot.memory)


def _blob_only_card(scene: Scene, store: InMemoryObjectStore, key: str) -> tuple[DiscoveryDocumentCandidate, str]:
    """Add a candidate with a Turkish translation whose title is inline and whose description is only in its blob.

    Return the candidate and the storage key of its translation object.
    """
    owner = scene.candidate(key, title={"de": GERMAN_TITLE})
    scene.mention(owner, scene.procedure(), excerpt="Bitte Ausweis mitbringen")
    current_hash = CandidateUnits(SourceRepository(scene.session), store).units_for([owner.id])[owner.id].source_hash
    stored = TranslationStore(store).write(owner.id, payload("tr", TURKISH_TITLE, TURKISH_DESCRIPTION))
    scene.session.add(
        CandidateTranslation(
            candidate_id=owner.id,
            locale="tr",
            source_hash=current_hash,
            source=TranslationSource.MT,
            engine="llm",
            model="qwen",
            storage_key=stored.key,
            content_sha256=stored.content_sha256,
            size_bytes=stored.size_bytes,
            title=TURKISH_TITLE,
        )
    )
    scene.session.flush()
    return owner, stored.key


def _item(body: dict, key: str) -> dict:
    return next(item for item in body["items"] if item["key"] == key)


def _claimed(session: Session, locale: str = "en") -> tuple[DiscoveryDocumentCandidate, TranslationTask, ApiKey]:
    candidate, task = queued_task(session, locale)
    key = make_key(session)
    claimed_by(session, task, key)
    return candidate, task, key


def _complete(
    session: Session, key: ApiKey, item: TranslationCompleteItem, store: ObjectStore
) -> list[TranslationItemResult]:
    completion = TranslationCompletion(session, store, clock=lambda: NOW, pages=ProcedurePageReads.for_session(session))
    return completion.complete(key.id, [item])


def _rows(session: Session) -> list[CandidateTranslation]:
    return list(session.scalars(select(CandidateTranslation)))


def test_a_write_keeps_the_description_in_the_blob_and_the_title_inline(db_session: Session) -> None:
    """Happy path (S16, D-37): the object holds title and description; the row holds the title and the pointer only."""
    _, task, key = _claimed(db_session)
    backend = BundleServingStore()

    (result,) = _complete(db_session, key, complete_item(task, db_session), backend)

    (row,) = _rows(db_session)
    assert result.outcome is TranslationOutcome.STORED
    assert row.title == ENGLISH_TITLE
    assert row.storage_key is not None
    assert TranslationStore(backend).read(row.storage_key).description == ENGLISH_DESCRIPTION
    assert "description" not in {column.name for column in CandidateTranslation.__table__.columns}


def test_a_rejected_rewrite_changes_neither_the_row_nor_the_store(db_session: Session) -> None:
    """Negative path (S16): a description that fails validation writes no object and leaves the row as it was."""
    candidate, task = queued_task(db_session, "en")
    stored_row(db_session, candidate, "en", unit_hash(db_session, candidate), key="k/old.json").title = "Alter Titel"
    db_session.flush()
    key = make_key(db_session)
    claimed_by(db_session, task, key)
    backend = BundleServingStore()

    (result,) = _complete(db_session, key, complete_item(task, db_session, description="Kontrolle\x07"), backend)

    (row,) = _rows(db_session)
    assert result.outcome is TranslationOutcome.REJECTED
    assert (row.title, row.storage_key) == ("Alter Titel", "k/old.json")
    assert backend.stored_keys() == []
    assert task.status is WorkTaskStatus.FAILED


def test_the_list_reads_each_card_description_from_its_blob(
    read_client: TestClient[Litestar], scene: Scene, store_slot: StoreSlot
) -> None:
    """Happy path (S16, D-46): the card takes its description from the blob, not from an inline column."""
    owner, _ = _blob_only_card(scene, store_slot.memory, "kindergeld")

    listed = _item(read_client.get(URL, params={"locale": "tr"}).json(), owner.key)

    assert (listed["title"], listed["description"], listed["text_locale"]) == (
        TURKISH_TITLE,
        TURKISH_DESCRIPTION,
        "tr",
    )


def test_the_list_answers_503_without_the_key_when_a_translation_blob_is_missing(
    read_client: TestClient[Litestar], scene: Scene, store_slot: StoreSlot
) -> None:
    """Negative path (S16, D-43): a set pointer whose blob is gone answers 503; no empty description is served."""
    _, storage_key = _blob_only_card(scene, store_slot.memory, "kindergeld")
    store_slot.memory.delete(storage_key)

    response = read_client.get(URL, params={"locale": "tr"})

    assert response.status_code == 503
    assert response.json()["detail"] == MISSING_BLOB_DETAIL
    assert storage_key not in response.text


def test_the_list_answers_503_without_the_key_when_a_translation_blob_is_not_a_payload(
    read_client: TestClient[Litestar], scene: Scene, store_slot: StoreSlot, caplog: pytest.LogCaptureFixture
) -> None:
    """Negative path (S16, D-54): a corrupt object answers 503 like a missing one; the key appears only in the log."""
    _, storage_key = _blob_only_card(scene, store_slot.memory, "kindergeld")
    store_slot.memory.put(storage_key, b"not json", "application/json")

    with caplog.at_level(logging.ERROR, logger="app.shared.object_store.http"):
        response = read_client.get(URL, params={"locale": "tr"})

    assert response.status_code == 503
    assert response.json()["detail"] == MISSING_BLOB_DETAIL
    assert storage_key not in response.text
    assert any(storage_key in record.getMessage() for record in caplog.records)


def test_the_detail_reads_the_description_from_its_blob(
    read_client: TestClient[Litestar], scene: Scene, store_slot: StoreSlot
) -> None:
    """Happy path (S16): the detail card and its translation summary come from the same blob read."""
    owner, _ = _blob_only_card(scene, store_slot.memory, "kindergeld")

    detail = read_client.get(f"{URL}/{owner.id}", params={"locale": "tr"}).json()

    assert (detail["title"], detail["description"], detail["text_locale"]) == (
        TURKISH_TITLE,
        TURKISH_DESCRIPTION,
        "tr",
    )


def test_the_backlog_finds_a_row_without_a_title(db_session: Session) -> None:
    """Happy path (S16): an untitled index row is still found by the backlog query, which filters on the title."""
    candidate = unit_candidate(db_session)
    stored_row(db_session, candidate, "en", unit_hash(db_session, candidate))

    gap = TranslationRepository(db_session).card_text_gap(None, 10)

    assert gap == [(candidate.id, "en")]


def test_the_backlog_skips_a_row_with_a_title(db_session: Session) -> None:
    """Negative path (S16): a titled row is not returned by the backlog query."""
    candidate = unit_candidate(db_session)
    row = stored_row(db_session, candidate, "en", unit_hash(db_session, candidate))
    row.title = ENGLISH_TITLE
    db_session.flush()

    assert TranslationRepository(db_session).card_text_gap(None, 10) == []
