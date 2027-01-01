"""Registry item translations: a registry item's German name and description are queued, claimed and stored (D4a, step 2)."""

from __future__ import annotations

from typing import Final
from uuid import UUID, uuid4

import pytest
from app.features.discovery.services.page_reads import ProcedurePageReads
from app.features.documents.services.static_text import StaticTextReader
from app.features.items.domain.description import DESCRIPTION_ORIGIN
from app.features.resolution.services.documents import SummaryWrite, write_summary
from app.features.resolution.services.packet import SUMMARY_ORIGIN
from app.features.translation.services.document_enqueue import DocumentEnqueuer
from app.features.translation.services.queue import TranslationQueue
from app.features.translation.services.translation import TranslationCompletion
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.models.search import WorkTaskStatus
from app.models.translation import DocumentTranslation, TranslationTask
from app.schema.translation.machine import (
    ClaimedTranslationTask,
    TranslationCompleteItem,
    TranslationFailRequest,
    TranslationOutcome,
)
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from sqlalchemy import select
from sqlalchemy.orm import Session

from features.resolution.controllers.support import new_key_id
from features.resolution.repositories.support import make_document, make_jurisdiction
from search_support import search_store
from translation_support import NOW, configured_locales

NAME: Final = "Geburtsurkunde"
DESCRIPTION: Final = "Die Geburtsurkunde belegt die Geburt eines Kindes."
SUMMARY: Final = "Der Reisepass wird beim Bürgeramt beantragt."
INPUT_HASH: Final = "c" * 64
LOCALE: Final = configured_locales()[0]


def _country(session: Session) -> Jurisdiction:
    """Insert a country jurisdiction with a unique code, the one registry items are filed under."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Deutschland"}, code=f"R{uuid4().hex[:8]}")
    session.add(row)
    session.flush()
    return row


def _registry_item(session: Session, name: str, description: str | None) -> Document:
    """Insert a registry item named ``name``; a German ``description`` is stored through the description writer's path."""
    row = Document(
        jurisdiction_id=_country(session).id,
        slug=f"item-{uuid4().hex[:12]}",
        title_i18n={"de": name},
        origin=DocumentOrigin.REGISTRY,
        item_kind="document",
    )
    session.add(row)
    session.flush()
    if description is not None:
        write_summary(
            search_store(), row, SummaryWrite(text=description, origin=DESCRIPTION_ORIGIN, input_hash=INPUT_HASH)
        )
        session.flush()
    return row


def _enqueue(session: Session, document: Document) -> int:
    """Queue the German unit of ``document`` for every target locale and return how many tasks changed."""
    return DocumentEnqueuer(session, object_store=search_store()).enqueue_document(document.id)


def _claim(session: Session, key_id: UUID) -> list[ClaimedTranslationTask]:
    """Lease every ready translation task to ``key_id`` and return the claimed items."""
    queue = TranslationQueue(session, clock=lambda: NOW, object_store=search_store())
    return list(queue.claim(key_id, limit=50).items)


def _claimed_for(session: Session, key_id: UUID, locale: str) -> ClaimedTranslationTask:
    """Return the claimed item of ``locale``, which exists once the item is queued."""
    (claimed,) = [item for item in _claim(session, key_id) if item.locale == locale]
    return claimed


def _complete(
    session: Session,
    store: ObjectStore | None,
    key_id: UUID,
    claimed: ClaimedTranslationTask,
    *,
    title: str,
    description: str,
) -> TranslationOutcome:
    """Post one translation of ``claimed`` through the completion, over ``store``, and return the outcome."""
    completion = TranslationCompletion(session, store, clock=lambda: NOW, pages=ProcedurePageReads.for_session(session))
    item = TranslationCompleteItem(
        task_id=claimed.task_id,
        source_hash=claimed.source_hash,
        title=title,
        description=description,
        engine="llm",
        model="test-model",
    )
    (result,) = completion.complete(key_id, [item])
    return result.outcome


def test_a_registry_item_is_claimed_with_its_name_and_description(db_session: Session) -> None:
    """Happy path: the German name and the German description of a registry item are queued and served together."""
    owner = _registry_item(db_session, NAME, DESCRIPTION)

    assert _enqueue(db_session, owner) == len(configured_locales())

    claimed = _claim(db_session, new_key_id(db_session))
    assert sorted(item.locale for item in claimed) == sorted(configured_locales())
    assert {(item.document_id, item.title, item.description) for item in claimed} == {(owner.id, NAME, DESCRIPTION)}


def test_a_registry_item_without_a_description_is_claimed_with_its_name(db_session: Session) -> None:
    """Happy path: a registry item with only a name is queued, and its claim carries the name and an empty description."""
    owner = _registry_item(db_session, NAME, None)

    assert _enqueue(db_session, owner) == len(configured_locales())

    claimed = _claim(db_session, new_key_id(db_session))
    assert {(item.document_id, item.title, item.description) for item in claimed} == {(owner.id, NAME, "")}


def test_completing_an_item_task_stores_the_translated_name_and_description(db_session: Session) -> None:
    """Happy path: the posted name becomes the locale's title and the description joins the map; the German text stays."""
    owner = _registry_item(db_session, NAME, DESCRIPTION)
    _enqueue(db_session, owner)
    key_id = new_key_id(db_session)
    claimed = _claimed_for(db_session, key_id, LOCALE)

    outcome = _complete(
        db_session, search_store(), key_id, claimed, title="Birth certificate", description="Proof of a child's birth."
    )

    assert outcome is TranslationOutcome.STORED
    assert owner.title_i18n == {"de": NAME, LOCALE: "Birth certificate"}
    assert StaticTextReader(search_store()).description_of(owner) == {
        "de": DESCRIPTION,
        LOCALE: "Proof of a child's birth.",
    }


def test_completing_a_resolved_document_task_leaves_its_title_unchanged(db_session: Session) -> None:
    """Negative path: a resolved document's summary translation stores its description and never its title."""
    document = make_document(db_session, make_jurisdiction(db_session))
    document.title_i18n = {"de": "Reisepass"}
    write_summary(search_store(), document, SummaryWrite(text=SUMMARY, origin=SUMMARY_ORIGIN, input_hash="b" * 64))
    db_session.flush()
    _enqueue(db_session, document)
    key_id = new_key_id(db_session)
    claimed = _claimed_for(db_session, key_id, LOCALE)

    _complete(db_session, search_store(), key_id, claimed, title="Passport", description="Summary in English.")

    assert document.title_i18n == {"de": "Reisepass"}


def test_completing_an_item_task_with_the_store_down_changes_nothing(db_session: Session) -> None:
    """Negative path: with the store down the completion raises the typed error (503), and no name, row or task changes."""
    owner = _registry_item(db_session, NAME, DESCRIPTION)
    _enqueue(db_session, owner)
    key_id = new_key_id(db_session)
    claimed = _claimed_for(db_session, key_id, LOCALE)

    with pytest.raises(ObjectStoreUnavailableError):
        _complete(db_session, None, key_id, claimed, title="Birth certificate", description="Proof.")

    assert owner.title_i18n == {"de": NAME}
    assert db_session.scalar(select(DocumentTranslation).where(DocumentTranslation.document_id == owner.id)) is None
    task = db_session.get(TranslationTask, claimed.task_id)
    assert task is not None
    assert task.status is WorkTaskStatus.CLAIMED


def test_a_failed_item_task_is_not_queued_again_until_its_text_changes(db_session: Session) -> None:
    """Negative path: a failed task at the current hash is not queued again; a changed German text queues anew."""
    owner = _registry_item(db_session, NAME, DESCRIPTION)
    key_id = new_key_id(db_session)
    assert _enqueue(db_session, owner) == len(configured_locales())
    queue = TranslationQueue(db_session, clock=lambda: NOW, object_store=search_store())
    claimed = _claim(db_session, key_id)
    assert len(claimed) == len(configured_locales())
    for task in claimed:
        queue.fail(key_id, TranslationFailRequest(task_id=task.task_id, error="too long", retryable=False))
    db_session.flush()

    assert _enqueue(db_session, owner) == 0

    write_summary(
        search_store(),
        owner,
        SummaryWrite(text=f"{DESCRIPTION} Neue Fassung.", origin=DESCRIPTION_ORIGIN, input_hash="d" * 64),
    )
    assert _enqueue(db_session, owner) == len(configured_locales())
