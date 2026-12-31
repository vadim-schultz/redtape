"""Item descriptions: the due route, the stored description and its input hash (D3a, steps 2 and 3)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.main import create_app
from app.models.discovery import CatalogueService, DiscoverySource
from app.models.document import Document
from app.models.items import DocumentServiceKey, EntryDecision, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.shared.object_store import InMemoryObjectStore
from app.shared.object_store import provider as object_store_provider
from app.shared.static_content import StaticContentStore
from httpx import Response
from litestar.testing import TestClient
from sqlalchemy.orm import Session

ITEMS_URL = "/api/v1/discovery/machine/items"
DUE_URL = f"{ITEMS_URL}/descriptions/due"
KEY = "99115005104000"


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def store() -> InMemoryObjectStore:
    """Return the in-memory object store that the routes serve."""
    return InMemoryObjectStore()


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch, store: InMemoryObjectStore) -> Iterator[TestClient]:
    """Return a client over the test session, with the machine routes on and ``store`` as the object store."""
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: store)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def key(db_session: Session) -> str:
    """Return a machine API key that the test session can verify."""
    service = ApiKeyService(ApiKeyRepository(db_session))
    issued = service.issue("discovery-ingest")
    service.verify(issued)
    db_session.flush()
    return issued


@pytest.fixture
def germany(db_session: Session) -> Jurisdiction:
    """Return the country jurisdiction DE that the federal service rows and the items are filed under."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Deutschland"}, code="DE")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def berlin(db_session: Session) -> Jurisdiction:
    """Return the state jurisdiction 09 for the state row of a service."""
    row = Jurisdiction(kind=JurisdictionKind.REGION, name_i18n={"de": "Bayern"}, code="09")
    db_session.add(row)
    db_session.flush()
    return row


def _sha(text: str) -> str:
    """Return the SHA-256 of ``text``, as the entry hash of the decision and the link tables."""
    return hashlib.sha256(text.encode()).hexdigest()


def _expected_hash(name: str, digests: list[str]) -> str:
    """Return the input hash that the item description rule names: origin, name and the sorted digests."""
    body = json.dumps(["item-description-v1", name, *sorted(digests)], ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


def _item(db_session: Session, jurisdiction: Jurisdiction, name: str, *, item_kind: str = "document") -> Document:
    """Insert a registry item named ``name``, with no description and no input hash."""
    row = Document(
        jurisdiction_id=jurisdiction.id,
        slug=f"item-{uuid4().hex[:12]}",
        title_i18n={"de": name},
        origin=DocumentOrigin.REGISTRY,
        item_kind=item_kind,
    )
    db_session.add(row)
    db_session.flush()
    return row


def _key(db_session: Session, leika_key: str, item: Document | None) -> None:
    """Assign the service key to ``item``, or record that the key has no item when ``item`` is ``None``."""
    db_session.add(DocumentServiceKey(leika_key=leika_key, document_id=None if item is None else item.id))
    db_session.flush()


def _service(
    db_session: Session,
    store: InMemoryObjectStore,
    jurisdiction: Jurisdiction,
    *,
    external_id: str,
    key: str | None,
    text: str | None,
) -> CatalogueService:
    """Insert a catalogue service whose German description is ``text``, stored as a blob, or none when ``text`` is None."""
    row = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=external_id,
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        steckbrief_key=key,
        pipeline_stage="T0",
    )
    if text is not None:
        pointer = StaticContentStore(store).put_json("catalogue-description", external_id, {"de": text})
        row.description_storage_key = pointer.storage_key
        row.description_sha256 = pointer.content_sha256
        row.description_size_bytes = pointer.size_bytes
    db_session.add(row)
    db_session.flush()
    return row


def _linked_entry(db_session: Session, item: Document, text: str) -> None:
    """Record a decision that links the entry ``text`` to ``item``, through a service with no description."""
    service = _service(
        db_session, InMemoryObjectStore(), _country(db_session), external_id=f"e-{uuid4().hex}", key=None, text=None
    )
    db_session.add(
        ServiceRequirement(
            catalogue_service_id=service.id, position=0, entry_kind="requirement", text=text, text_sha256=_sha(text)
        )
    )
    db_session.add(
        EntryDecision(
            text_sha256=_sha(text),
            linker_version="link-test",
            candidates_sha256=_sha("c"),
            outcome="decided",
            attempts=1,
        )
    )
    db_session.add(EntryLink(text_sha256=_sha(text), document_id=item.id, finder_model="f", confirmer_model="c"))
    db_session.flush()


def _country(db_session: Session) -> Jurisdiction:
    """Return the country row of the test, which the entry services are filed under."""
    return db_session.query(Jurisdiction).filter_by(code="DE").one()


def _due(client: TestClient, key: str, **params: object) -> dict[str, object]:
    """Call the due route with the machine key and return its JSON body; the status must be 200."""
    response = client.get(DUE_URL, params=params, headers={"X-API-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def test_due_descriptions_group_the_service_texts_of_an_item(
    client: TestClient,
    key: str,
    db_session: Session,
    germany: Jurisdiction,
    berlin: Jurisdiction,
    store: InMemoryObjectStore,
) -> None:
    """A federal and a state text feed one item: the federal text comes first, and the hash counts both digests."""
    item = _item(db_session, germany, "Personalausweis")
    federal = _service(db_session, store, germany, external_id="pvog:leika:1", key=KEY, text="Bundestext zum Ausweis.")
    state = _service(db_session, store, berlin, external_id="pvog:09:lb:1", key=KEY, text="Landestext zum Ausweis.")
    _key(db_session, KEY, item)

    body = _due(client, key)

    assert body["next_cursor"] is None
    assert body["items"] == [
        {
            "document_id": str(item.id),
            "name": "Personalausweis",
            "input_hash": _expected_hash("Personalausweis", [federal.description_sha256, state.description_sha256]),
            "excerpts": ["Bundestext zum Ausweis.", "Landestext zum Ausweis."],
        }
    ]


def test_a_second_list_item_is_described_from_the_entry_texts_that_link_to_it(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction
) -> None:
    """An item with no service key takes its inputs from the entry texts that link to it."""
    item = _item(db_session, germany, "Geburtsurkunde")
    _linked_entry(db_session, item, "Die Geburtsurkunde vorlegen.")

    body = _due(client, key)

    assert body["items"] == [
        {
            "document_id": str(item.id),
            "name": "Geburtsurkunde",
            "input_hash": _expected_hash("Geburtsurkunde", [_sha("Die Geburtsurkunde vorlegen.")]),
            "excerpts": ["Die Geburtsurkunde vorlegen."],
        }
    ]


def test_an_item_with_an_unchanged_input_hash_is_not_due(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction, store: InMemoryObjectStore
) -> None:
    """An item whose stored hash equals its input hash is not returned, and its blob is not read."""
    item = _item(db_session, germany, "Personalausweis")
    federal = _service(db_session, InMemoryObjectStore(), germany, external_id="pvog:leika:2", key=KEY, text="Text.")
    _key(db_session, KEY, item)
    item.summary_input_hash = _expected_hash("Personalausweis", [federal.description_sha256])
    db_session.flush()

    body = _due(client, key)

    assert body["items"] == []


def test_a_second_list_item_with_no_linked_entry_is_not_due(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction
) -> None:
    """A second-list item with no linked entry has no input, so no description is due for it."""
    _item(db_session, germany, "Vollmacht")

    assert _due(client, key)["items"] == []


def test_due_descriptions_page_by_cursor(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction, store: InMemoryObjectStore
) -> None:
    """A full page of items returns the cursor of its last item, and the next page starts after it."""
    first = _item(db_session, germany, "Aaa Dokument")
    second = _item(db_session, germany, "Bbb Dokument")
    _linked_entry(db_session, first, "Erster Eintrag.")
    _linked_entry(db_session, second, "Zweiter Eintrag.")

    page = _due(client, key, limit=1)
    assert [entry["document_id"] for entry in page["items"]] == [str(min(first.id, second.id))]
    assert page["next_cursor"] == str(min(first.id, second.id))

    rest = _due(client, key, limit=1, cursor=page["next_cursor"])
    assert [entry["document_id"] for entry in rest["items"]] == [str(max(first.id, second.id))]


def test_due_descriptions_need_a_configured_object_store(
    client: TestClient,
    key: str,
    db_session: Session,
    germany: Jurisdiction,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without an object store a due item cannot be read, so the route answers 503 and names no key."""
    item = _item(db_session, germany, "Personalausweis")
    _service(db_session, InMemoryObjectStore(), germany, external_id="pvog:leika:3", key=KEY, text="Text.")
    _key(db_session, KEY, item)
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: None)

    response = client.get(DUE_URL, headers={"X-API-Key": key})

    assert response.status_code == 503


MODEL = "@cf/openai/gpt-oss-120b"
ORIGIN = "item-description-v1"


def _put_description(client: TestClient, key: str, document_id: UUID, body: dict[str, object]) -> Response:
    """Send one ``PUT`` of a description for ``document_id`` with the machine key."""
    return client.put(f"{ITEMS_URL}/{document_id}/description", json=body, headers={"X-API-Key": key})


def test_put_description_stores_the_german_text_hash_and_model(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction, store: InMemoryObjectStore
) -> None:
    """A description with the current input hash is stored with its hash, its model and its origin; a repeat is unchanged."""
    item = _item(db_session, germany, "Personalausweis")
    federal = _service(db_session, store, germany, external_id="pvog:leika:4", key=KEY, text="Bundestext.")
    _key(db_session, KEY, item)
    current = _expected_hash("Personalausweis", [federal.description_sha256 or ""])
    body = {"description": "Der Personalausweis ist ein Ausweis.", "input_hash": current, "model": MODEL}

    first = _put_description(client, key, item.id, body)
    assert first.status_code == 200
    assert first.json() == {"status": "stored"}
    db_session.flush()
    db_session.refresh(item)
    assert item.summary_input_hash == current
    assert item.summary_model == MODEL
    assert item.summary_origin == ORIGIN
    assert StaticContentStore(store).get_json(item.description_pointer) == {"de": body["description"]}

    second = _put_description(client, key, item.id, body)
    assert second.json() == {"status": "unchanged"}


def test_put_description_with_an_old_hash_is_stale_and_writes_nothing(
    client: TestClient, key: str, db_session: Session, germany: Jurisdiction, store: InMemoryObjectStore
) -> None:
    """A description built from older inputs is stale: nothing is written. A suggestion document answers 404."""
    item = _item(db_session, germany, "Personalausweis")
    _service(db_session, store, germany, external_id="pvog:leika:5", key=KEY, text="Bundestext.")
    _key(db_session, KEY, item)
    body = {"description": "Veralteter Text.", "input_hash": "0" * 64, "model": MODEL}

    stale = _put_description(client, key, item.id, body)

    assert stale.json() == {"status": "stale"}
    db_session.refresh(item)
    assert item.summary_input_hash is None
    assert item.summary_model is None
    assert item.description_pointer is None

    suggestion = Document(
        jurisdiction_id=germany.id,
        slug=f"suggestion-{uuid4().hex[:12]}",
        title_i18n={"de": "Vorschlag"},
        origin=DocumentOrigin.SUGGESTION,
    )
    db_session.add(suggestion)
    db_session.flush()
    assert _put_description(client, key, suggestion.id, body).status_code == 404
