"""Item search: under ``DOCUMENTS_SOURCE=registry`` a query finds registry items by their text in every site locale (D4b, step 1)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.features.translation.domain.source_hash import evidence_key
from app.main import create_app
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentOrigin
from app.models.translation import EvidenceTranslation
from app.shared.documents_source import DocumentsSource
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.object_store import provider as object_store_provider
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from scripts.sweep_static_content import POINTER_SOURCES, collect_references
from sqlalchemy.orm import Session

from features.items.machine_support import REFRESH_URL, refresh
from features.items.support import assign_key, entry, item, service
from search_support import make_candidate

LIST_URL = "/api/v1/documents"
KEY_CERTIFICATE = "99115001000000"
KEY_MOVE = "99115002000000"
OTHER_KEY = "99115003000000"


class RecordingStore(InMemoryObjectStore):
    """An in-memory store that remembers the key of every put, so a test can count the puts."""

    def __init__(self) -> None:
        """Start with no puts."""
        super().__init__()
        self.keys: list[str] = []

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Remember ``key`` and store the object."""
        self.keys.append(key)
        super().put(key, data, content_type)


class OutageStore(InMemoryObjectStore):
    """A store whose every put fails as an outage of the object store does."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Raise the typed outage error without storing anything."""
        raise ObjectStoreUnavailableError("the object store is down")


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> RecordingStore:
    """Serve one recording store to every request of the test."""
    backend = RecordingStore()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: backend)
    return backend


@pytest.fixture
def search_client(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, store: RecordingStore
) -> Iterator[TestClient[Litestar]]:
    """Return one client over the test session: the machine routes and the public documents routes, on the registry."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.REGISTRY)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def machine_key(db_session: Session) -> str:
    """Return a machine API key that the test session can verify."""
    keys = ApiKeyService(ApiKeyRepository(db_session))
    issued = keys.issue("discovery-ingest")
    keys.verify(issued)
    db_session.flush()
    return issued


@pytest.fixture
def scene(db_session: Session, country: Jurisdiction) -> dict[str, Document]:
    """Return three registry items with English names; the third has a service titled "Umzug" that reads "moving" in English."""
    certificate = item(db_session, country, "Geburtsurkunde")
    certificate.title_i18n = {"de": "Geburtsurkunde", "en": "Birth certificate"}
    birth = item(db_session, country, "Geburt melden", item_kind="task")
    birth.title_i18n = {"de": "Geburt melden", "en": "Register a birth"}
    move = item(db_session, country, "Wohnsitz anmelden", item_kind="task")
    move.title_i18n = {"de": "Wohnsitz anmelden", "en": "Register a change of address"}
    assign_key(db_session, KEY_MOVE, move)
    service(db_session, country, external_id="pvog:leika:umzug", key=KEY_MOVE, title="Umzug")
    db_session.add(EvidenceTranslation(text_sha256=evidence_key("Umzug"), locale="en", text="moving"))
    db_session.flush()
    return {"certificate": certificate, "birth": birth, "move": move}


def _cards(client: TestClient[Litestar], query: str, locale: str) -> dict[str, str]:
    """Return the cards of the public list for ``query`` in ``locale``, as id to title."""
    response = client.get(LIST_URL, params={"q": query, "locale": locale})
    assert response.status_code == 200, response.text
    return {card["id"]: card["title"] for card in response.json()["items"]}


CASES = [
    pytest.param("de", "Geburt", {"certificate", "birth"}, id="de-Geburt"),
    pytest.param("en", "birth", {"certificate", "birth"}, id="en-birth"),
    pytest.param("de", "birth", {"certificate", "birth"}, id="de-birth"),
    pytest.param("de", "Umzug", {"move"}, id="de-Umzug"),
    pytest.param("en", "Umzug", {"move"}, id="en-Umzug"),
    pytest.param("en", "moving", {"move"}, id="en-moving"),
]
NAMES = {
    "de": {"certificate": "Geburtsurkunde", "birth": "Geburt melden", "move": "Wohnsitz anmelden"},
    "en": {"certificate": "Birth certificate", "birth": "Register a birth", "move": "Register a change of address"},
}


@pytest.mark.parametrize(("locale", "query", "expected"), CASES)
def test_a_search_for_birth_or_umzug_in_any_language_returns_named_items_only(
    search_client: TestClient[Litestar],
    scene: dict[str, Document],
    machine_key: str,
    locale: str,
    query: str,
    expected: set[str],
) -> None:
    """Happy path: each query returns the exact items it names, each under its name in the request locale."""
    refresh(search_client, machine_key)

    cards = _cards(search_client, query, locale)

    assert set(cards) == {str(scene[name].id) for name in expected}
    assert cards == {str(scene[name].id): NAMES[locale][name] for name in expected}


def test_sweep_keeps_the_search_text_of_an_item(
    search_client: TestClient[Litestar],
    store: RecordingStore,
    db_session: Session,
    scene: dict[str, Document],
    machine_key: str,
) -> None:
    """Happy path: every search text blob of an item is named by a pointer, so the orphan sweep keeps it."""
    refresh(search_client, machine_key)

    prefix = f"search/v1/{scene['certificate'].id}/"
    blobs = {key for key in store.keys if key.startswith(prefix)}

    assert blobs, "no search text blob was written for the item"
    assert blobs <= collect_references(db_session, POINTER_SOURCES)


def test_a_search_never_returns_an_entry_text_or_a_resolved_document(
    search_client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    scene: dict[str, Document],
    machine_key: str,
) -> None:
    """Negative path: an entry, a candidate and a resolved document that hold "Geburt" are not returned; nonsense finds nothing."""
    other = service(db_session, country, external_id="pvog:leika:geburt", key=OTHER_KEY, title="Geburt")
    entry(db_session, other, "Geburt nachweisen", position=0)
    make_candidate(db_session, title="Geburt")
    db_session.add(
        Document(
            jurisdiction_id=country.id,
            slug="resolved-geburt",
            title_i18n={"de": "Geburt"},
            origin=DocumentOrigin.RESOLVED,
        )
    )
    db_session.flush()
    refresh(search_client, machine_key)

    assert set(_cards(search_client, "Geburt", "de")) == {str(scene["certificate"].id), str(scene["birth"].id)}
    assert _cards(search_client, "qzxvwjk", "de") == {}


def test_a_failed_put_leaves_the_item_search_row_unchanged(
    search_client: TestClient[Litestar],
    db_session: Session,
    scene: dict[str, Document],
    machine_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path: a put that fails answers 503 and keeps the stored search text of the item."""
    refresh(search_client, machine_key)
    scene["certificate"].title_i18n = {"de": "Urkunde neu"}
    db_session.flush()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: OutageStore())

    response = search_client.post(REFRESH_URL, json={"cursor": None, "limit": 50}, headers={"X-API-Key": machine_key})

    assert response.status_code == 503, response.text
    assert set(_cards(search_client, "Geburtsurkunde", "de")) == {str(scene["certificate"].id)}


def test_an_unchanged_search_text_makes_no_put(
    search_client: TestClient[Litestar],
    store: RecordingStore,
    scene: dict[str, Document],
    machine_key: str,
) -> None:
    """Negative path: a refresh over unchanged items writes no search text and puts no blob."""
    first = refresh(search_client, machine_key)
    puts = len(store.keys)

    second = refresh(search_client, machine_key)

    assert first["search_texts"] == 6
    assert second["search_texts"] == 0
    assert len(store.keys) == puts


def test_resolved_source_search_is_unchanged(
    search_client: TestClient[Litestar],
    monkeypatch: pytest.MonkeyPatch,
    scene: dict[str, Document],
) -> None:
    """Regression: under ``resolved`` the registry items stay out of the public list, as before D4b."""
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.RESOLVED)

    assert _cards(search_client, "Geburt", "de") == {}
