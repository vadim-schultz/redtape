"""Machine routes of the item registry: PUT items, GET registry and GET keys (D1, step 4)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.main import create_app
from app.models.discovery import CatalogueService, DiscoverySource
from app.models.document import Document
from app.models.items import DocumentServiceKey
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

ITEMS_URL = "/api/v1/discovery/machine/items"
REGISTRY_URL = f"{ITEMS_URL}/registry"
KEYS_URL = f"{ITEMS_URL}/keys"
WOHNSITZ_KEY = "99115005104000"


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Return a client over the test session, with the machine routes switched on."""
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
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
    """Return the country jurisdiction DE that registry items are filed under."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Deutschland"}, code="DE")
    db_session.add(row)
    db_session.flush()
    return row


def _put(client: TestClient[Litestar], key: str, items: list[dict[str, object]], unnamed: list[str] | None = None):
    """Send one ``PUT`` of registry items with the machine key."""
    body = {"items": items, "unnamed_keys": unnamed or []}
    return client.put(ITEMS_URL, json=body, headers={"X-API-Key": key})


def _item(name: str, keys: list[str], item_kind: str = "task") -> dict[str, object]:
    """Return one item of a ``PUT`` body."""
    return {"name": name, "item_kind": item_kind, "keys": keys}


def _registry_count(db_session: Session) -> int:
    """Count the registry documents."""
    stmt = select(func.count()).select_from(Document).where(Document.origin == DocumentOrigin.REGISTRY)
    return int(db_session.scalar(stmt) or 0)


def test_put_items_groups_equal_names_and_is_idempotent(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Happy path: two spellings of one name make one item, and a repeat of the request changes nothing."""
    items = [_item("Wohnsitz anmelden", [WOHNSITZ_KEY]), _item("wohnsitz  anmelden!", ["99115005104001"])]

    first = _put(client, key, items)
    again = _put(client, key, items)

    assert first.status_code == 200
    assert first.json()["created"] == 1
    assert first.json()["keys_assigned"] == 2
    assert first.json()["refused"] == []
    assert again.json()["created"] == 0
    assert again.json()["existing"] == 1
    assert again.json()["keys_assigned"] == 0
    assert _registry_count(db_session) == 1


def test_keys_lists_only_undecided_keys_by_cursor(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Happy path: keys with a row are skipped, the federal title wins, and a key with no German title is skipped."""
    db_session.add_all(
        [
            CatalogueService(
                source=DiscoverySource.PVOG,
                external_id="pvog:leika:99115005104000",
                jurisdiction_id=germany.id,
                title_i18n={"de": "Wohnsitz anmelden"},
                steckbrief_key=WOHNSITZ_KEY,
                pipeline_stage="T0",
            ),
            CatalogueService(
                source=DiscoverySource.PVOG,
                external_id="pvog:02:lb:1",
                jurisdiction_id=germany.id,
                title_i18n={"de": "Wohnsitz (Land)"},
                steckbrief_key=WOHNSITZ_KEY,
                pipeline_stage="T0",
            ),
            CatalogueService(
                source=DiscoverySource.PVOG,
                external_id="pvog:leika:99115005200000",
                jurisdiction_id=germany.id,
                title_i18n={"de": "Geburt melden"},
                steckbrief_key="99115005200000",
                pipeline_stage="T0",
            ),
            CatalogueService(
                source=DiscoverySource.PVOG,
                external_id="pvog:leika:99115005400000",
                jurisdiction_id=germany.id,
                title_i18n={"en": "No German title"},
                steckbrief_key="99115005400000",
                pipeline_stage="T0",
            ),
            CatalogueService(
                source=DiscoverySource.PVOG,
                external_id="pvog:leika:99115005300000",
                jurisdiction_id=germany.id,
                title_i18n={"de": "Schon entschieden"},
                steckbrief_key="99115005300000",
                pipeline_stage="T0",
            ),
            DocumentServiceKey(leika_key="99115005300000", document_id=None),
        ]
    )
    db_session.flush()

    seen: list[tuple[str, str]] = []
    cursor: str | None = None
    for _ in range(5):
        params = {"limit": 1, **({"cursor": cursor} if cursor else {})}
        page = client.get(KEYS_URL, params=params, headers={"X-API-Key": key}).json()
        seen += [(row["key"], row["title"]) for row in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert seen == [(WOHNSITZ_KEY, "Wohnsitz anmelden"), ("99115005200000", "Geburt melden")]


def test_put_items_accepts_an_item_without_keys(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Happy path: an item with no key is stored, and GET registry lists it with its kind."""
    response = _put(client, key, [_item("Umzug melden", [], item_kind="task")])

    assert response.status_code == 200
    assert response.json()["created"] == 1
    registry = client.get(REGISTRY_URL, headers={"X-API-Key": key}).json()["items"]
    assert [(row["name"], row["item_kind"]) for row in registry] == [("Umzug melden", "task")]


def test_put_items_refuses_a_general_name_and_records_its_keys_with_no_item(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Negative path: a general name is refused and its key gets no item, while the other item is stored."""
    response = _put(
        client,
        key,
        [
            _item("Antrag", ["99115005600000"], item_kind="document"),
            _item("Personalausweis", ["99115005700000"], "document"),
        ],
    )

    assert response.json()["refused"] == ["Antrag"]
    assert response.json()["created"] == 1
    no_item = db_session.get(DocumentServiceKey, "99115005600000")
    assert no_item is not None and no_item.document_id is None
    assert db_session.get(DocumentServiceKey, "99115005700000").document_id is not None


def test_put_items_refuses_a_request_with_a_bad_key(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Negative path: a key that is not 14 digits answers 422 and writes no row, not even for the valid item."""
    response = _put(client, key, [_item("Wohnsitz anmelden", [WOHNSITZ_KEY]), _item("Umzug melden", ["9911500510400"])])

    assert response.status_code == 422
    assert _registry_count(db_session) == 0
    assert db_session.get(DocumentServiceKey, WOHNSITZ_KEY) is None


def test_put_items_keeps_the_first_assignment_of_a_key(
    client: TestClient[Litestar], db_session: Session, key: str, germany: Jurisdiction
) -> None:
    """Negative path: a key that already belongs to an item stays there, and the second claim is listed as a conflict."""
    _put(client, key, [_item("Wohnsitz anmelden", ["99115005800000"])])

    second = _put(client, key, [_item("Personalausweis", ["99115005800000"], item_kind="document")])

    assert second.json()["conflicts"] == ["99115005800000"]
    assert second.json()["created"] == 1
    assert second.json()["keys_assigned"] == 0
    owner = db_session.get(DocumentServiceKey, "99115005800000").document_id
    assert db_session.get(Document, owner).title_i18n == {"de": "Wohnsitz anmelden"}


def test_item_routes_need_a_machine_key(client: TestClient[Litestar], germany: Jurisdiction) -> None:
    """Negative path: each item route answers 401 without a machine key."""
    assert client.put(ITEMS_URL, json={"items": [], "unnamed_keys": []}).status_code == 401
    assert client.get(REGISTRY_URL).status_code == 401
    assert client.get(KEYS_URL).status_code == 401


def test_put_items_without_the_country_jurisdiction_writes_nothing(
    client: TestClient[Litestar], db_session: Session, key: str
) -> None:
    """Negative path: with no DE jurisdiction, the request answers 404 and no row is written."""
    response = _put(client, key, [_item("Wohnsitz anmelden", [WOHNSITZ_KEY])])

    assert response.status_code == 404
    assert "jurisdiction" in response.json()["detail"]
    assert _registry_count(db_session) == 0
    assert db_session.get(DocumentServiceKey, WOHNSITZ_KEY) is None
