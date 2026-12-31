"""Page texts of the refresh: the German texts of each item page are queued for translation in each target locale (D4a, step 3)."""

from __future__ import annotations

from app.features.translation.domain.source_hash import evidence_key
from app.features.translation.services.queue import TranslationQueue
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.search import WorkTaskStatus
from app.models.translation import EvidenceTranslation, TranslationTask
from app.schema.translation.machine import TranslationFailRequest
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from features.items.machine_support import REFRESH_URL, SERVICE_TITLE, refresh, register, upsert_service
from features.items.support import assign_key, entry, item, link, service
from features.resolution.controllers.support import new_key_id
from search_support import search_store
from translation_support import NOW, configured_locales

LEIKA = "99115005104000"
ENTRY = "Personalausweis vorlegen"
CONDITION = "Bei Geburt im Inland"
FORM = "Antrag ausfüllen"
FORM_URL = "https://formular.bund.example/antrag.pdf"
PAGE_TEXTS = frozenset({ENTRY, CONDITION, FORM, SERVICE_TITLE})
LOCALE = configured_locales()[0]


def _store_service(client: TestClient[Litestar], key: str, country: Jurisdiction) -> None:
    """Store the service of ``LEIKA`` with a requirement that has a condition and a form."""
    upsert_service(
        client,
        key,
        country,
        LEIKA,
        entries=[
            {"entry_kind": "requirement", "text": ENTRY, "condition": CONDITION, "url": None},
            {"entry_kind": "form", "text": FORM, "condition": None, "url": FORM_URL},
        ],
    )


def _pending_pairs(session: Session) -> set[tuple[str, str]]:
    """Return the ``(German text, locale)`` pairs of the open evidence tasks."""
    stmt = select(TranslationTask.evidence_text, TranslationTask.locale).where(
        TranslationTask.evidence_sha256.is_not(None), TranslationTask.status == WorkTaskStatus.PENDING
    )
    return set(session.execute(stmt).tuples().all())


def _name_locales(session: Session, owner: Document) -> set[str]:
    """Return the locales in which the name of ``owner`` is queued."""
    return set(session.scalars(select(TranslationTask.locale).where(TranslationTask.document_id == owner.id)))


def _refresh_all(client: TestClient[Litestar], key: str) -> int:
    """Run the refresh over every page of registry items and return the sum of the translation tasks it queued."""
    total, cursor = 0, None
    while True:
        response = client.post(REFRESH_URL, json={"cursor": cursor, "limit": 50}, headers={"X-API-Key": key})
        assert response.status_code == 200, response.text
        body = response.json()
        total += body["translation_tasks"]
        cursor = body["next_cursor"]
        if cursor is None:
            return total


def test_refresh_queues_names_and_page_texts_for_each_target_locale(
    machine_client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    machine_key: str,
) -> None:
    """Happy path: one refresh queues the item's name and each German text of its page, in every target locale."""
    owner = register(db_session, country, "Personalausweis", LEIKA)
    _store_service(machine_client, machine_key, country)

    body = refresh(machine_client, machine_key)

    assert _name_locales(db_session, owner) == set(configured_locales())
    assert _pending_pairs(db_session) == {(text, locale) for text in PAGE_TEXTS for locale in configured_locales()}
    assert body["translation_tasks"] == len(configured_locales()) * (1 + len(PAGE_TEXTS))


def test_refresh_queues_the_texts_of_every_used_for_window(
    machine_client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    machine_key: str,
) -> None:
    """Happy path: a used-for line beyond the first 50 has its texts queued too, so no window is left untranslated."""
    target = item(db_session, country, "Bescheinigung")
    for number in range(51):
        user = item(db_session, country, f"Nutzer {number:02d}")
        key = f"99{number:012d}"
        assign_key(db_session, key, user)
        using = service(db_session, country, external_id=f"pvog:leika:u{number}", key=key, title=f"Dienst {number}")
        entry(db_session, using, f"Nachweis {number:02d} vorlegen", position=0)
        link(db_session, f"Nachweis {number:02d} vorlegen", target)

    _refresh_all(machine_client, machine_key)

    texts = {text for text, _ in _pending_pairs(db_session)}
    assert {"Nachweis 50 vorlegen", "Dienst 50"} <= texts


def test_refresh_skips_stored_and_failed_page_texts(
    machine_client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    machine_key: str,
) -> None:
    """Negative path: a text with a stored translation, or a failed task at its hash, is not queued again."""
    register(db_session, country, "Personalausweis", LEIKA)
    _store_service(machine_client, machine_key, country)
    db_session.add(EvidenceTranslation(text_sha256=evidence_key(FORM), locale=LOCALE, text="Fill in the form"))
    db_session.flush()
    refresh(machine_client, machine_key)
    assert (ENTRY, LOCALE) in _pending_pairs(db_session)
    assert (FORM, LOCALE) not in _pending_pairs(db_session)

    queue = TranslationQueue(db_session, clock=lambda: NOW, object_store=search_store())
    key_id = new_key_id(db_session)
    claimed = queue.claim(key_id, limit=50).items
    assert any(task.description == CONDITION and task.locale == LOCALE for task in claimed)
    for task in claimed:
        if task.description == CONDITION and task.locale == LOCALE:
            queue.fail(key_id, TranslationFailRequest(task_id=task.task_id, error="too long", retryable=False))
        else:
            queue.release(key_id, [task.task_id], "test")
    db_session.flush()

    assert _refresh_all(machine_client, machine_key) == 0
    failed = db_session.scalars(
        select(TranslationTask.status).where(
            TranslationTask.evidence_text == CONDITION, TranslationTask.locale == LOCALE
        )
    ).all()
    assert list(failed) == [WorkTaskStatus.FAILED]
