"""Claim payloads live in the object store behind a pointer row: metadata (S3), then every kind (S17)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import app.features.auth.controllers.guard_session as guard_session_module
import httpx
import pytest
from app.config import settings
from app.features.discovery.services import emit
from app.features.discovery.services.claim_drafts import CLAIM_METADATA_KIND
from app.main import create_app
from app.models.discovery import DiscoveryClaim
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.shared.object_store import InMemoryObjectStore
from app.shared.object_store import provider as object_store_provider
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from test_discovery_machine_api import BATCH_URL, _batch_item, _issue_key

ENTITIES_URL = "/api/v1/discovery/machine/entities"
CLAIMS_URL = "/api/v1/discovery/machine/claims"
PAYLOAD = {"kurztext": "Kurz", "description_i18n": {"de": "Beschreibung"}}
NEW_DOCUMENT_PAYLOAD = {"title_i18n": {"de": "Ausweis"}, "official_url": "https://example.gov/doc"}


class RecordingStore(InMemoryObjectStore):
    """In-memory store that counts every put, so a test can assert that a request made no put."""

    def __init__(self) -> None:
        """Start empty with no put recorded."""
        super().__init__()
        self.puts = 0

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Count the put, then store the object."""
        self.puts += 1
        super().put(key, data, content_type)


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    jurisdiction = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        name_i18n={"en": "Testland"},
        code=f"T{uuid.uuid4().hex[:8]}",
    )
    db_session.add(jurisdiction)
    db_session.flush()
    return jurisdiction


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> RecordingStore:
    """Serve one recording store as the object store of every discovery route."""
    recorder = RecordingStore()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: recorder)
    return recorder


def _entity_id(client: TestClient[Litestar], key: str, country: Jurisdiction) -> uuid.UUID:
    batch = client.post(
        BATCH_URL,
        json={"items": [_batch_item(country, external_id="s3-target")]},
        headers={"X-API-Key": key},
    )
    assert batch.status_code == 201
    entity = client.post(
        ENTITIES_URL,
        json={"catalogue_service_id": batch.json()["items"][0]["id"], "canonical_url": "https://example.gov/doc"},
        headers={"X-API-Key": key},
    )
    assert entity.status_code == 201
    return uuid.UUID(entity.json()["id"])


def _post_metadata(
    client: TestClient[Litestar], key: str, entity_id: uuid.UUID, payload: dict[str, object]
) -> httpx.Response:
    return client.post(
        CLAIMS_URL,
        json={"discovery_entity_id": str(entity_id), "kind": "metadata", "payload": payload},
        headers={"X-API-Key": key},
    )


def _post_claim(
    client: TestClient[Litestar], key: str, entity_id: uuid.UUID, kind: str, payload: dict[str, object]
) -> httpx.Response:
    return client.post(
        CLAIMS_URL,
        json={"discovery_entity_id": str(entity_id), "kind": kind, "payload": payload},
        headers={"X-API-Key": key},
    )


def _claim_count(db_session: Session, entity_id: uuid.UUID) -> int:
    stmt = select(func.count()).select_from(DiscoveryClaim).where(DiscoveryClaim.discovery_entity_id == entity_id)
    return int(db_session.scalar(stmt) or 0)


def _claim_blob_keys(store: RecordingStore) -> list[str]:
    """Return the keys of the stored metadata claim blobs, leaving out the catalogue's own objects."""
    return [key for key in store.stored_keys() if key.startswith(f"{CLAIM_METADATA_KIND}/")]


def test_metadata_claim_stores_blob_and_emit_reads_it_back(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, store: RecordingStore
) -> None:
    """A metadata claim stores its payload as one blob; the emit read path returns the same kurztext."""
    key = _issue_key(db_session)
    entity_id = _entity_id(client, key, country)

    response = _post_metadata(client, key, entity_id, PAYLOAD)

    assert response.status_code == 201
    blob_keys = _claim_blob_keys(store)
    assert len(blob_keys) == 1, blob_keys
    assert json.loads(store.get(blob_keys[0])) == PAYLOAD
    claim = db_session.get(DiscoveryClaim, uuid.UUID(response.json()["id"]))
    assert claim is not None
    assert claim.payload_pointer is not None
    assert emit.claim_payload_for_emit(claim, store)["kurztext"] == "Kurz"


def test_new_document_claim_stores_blob_and_emit_reads_it_back(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, store: RecordingStore
) -> None:
    """Happy (S17, D-50): a new_document claim writes one blob and a pointer; emit reads the same payload back."""
    key = _issue_key(db_session)
    entity_id = _entity_id(client, key, country)

    response = _post_claim(client, key, entity_id, "new_document", NEW_DOCUMENT_PAYLOAD)

    assert response.status_code == 201
    blob_keys = _claim_blob_keys(store)
    assert len(blob_keys) == 1, blob_keys
    assert json.loads(store.get(blob_keys[0])) == NEW_DOCUMENT_PAYLOAD
    claim = db_session.get(DiscoveryClaim, uuid.UUID(response.json()["id"]))
    assert claim is not None
    assert claim.payload_pointer is not None
    assert emit.claim_payload_for_emit(claim, store) == NEW_DOCUMENT_PAYLOAD


def test_new_requirement_claim_stores_blob_and_emit_reads_it_back(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, store: RecordingStore
) -> None:
    """Happy path (S17, D-50): a new_requirement claim writes one blob and a pointer; the pointer reads back the payload."""
    key = _issue_key(db_session)
    entity_id = _entity_id(client, key, country)
    payload = {"parent_document_id": str(uuid.uuid4()), "required_document_id": str(uuid.uuid4())}

    response = _post_claim(client, key, entity_id, "new_requirement", payload)

    assert response.status_code == 201
    blob_keys = _claim_blob_keys(store)
    assert len(blob_keys) == 1, blob_keys
    assert json.loads(store.get(blob_keys[0])) == payload
    claim = db_session.get(DiscoveryClaim, uuid.UUID(response.json()["id"]))
    assert claim is not None
    assert claim.payload_pointer is not None
    assert emit.claim_payload_for_emit(claim, store) == payload


def test_invalid_new_document_payload_answers_422_and_makes_no_put(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, store: RecordingStore
) -> None:
    """Negative (S17, D-50): a new_document payload without official_url answers 422, makes no put and writes no row."""
    key = _issue_key(db_session)
    entity_id = _entity_id(client, key, country)
    puts_before_claim = store.puts

    response = _post_claim(client, key, entity_id, "new_document", {"title_i18n": {"de": "Ausweis"}})

    assert response.status_code == 422
    assert store.puts == puts_before_claim
    assert _claim_blob_keys(store) == []
    assert _claim_count(db_session, entity_id) == 0


def test_invalid_metadata_payload_answers_422_and_makes_no_put(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, store: RecordingStore
) -> None:
    """A metadata payload that fails the schema answers 422, makes no put and writes no row."""
    key = _issue_key(db_session)
    entity_id = _entity_id(client, key, country)
    puts_before_claim = store.puts

    response = _post_metadata(client, key, entity_id, {"kurztext": 42})

    assert response.status_code == 422
    assert store.puts == puts_before_claim
    assert _claim_blob_keys(store) == []
    assert _claim_count(db_session, entity_id) == 0


def test_metadata_claim_answers_503_when_store_unavailable(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no object store configured for the claim, a metadata claim answers 503 and writes no row."""
    key = _issue_key(db_session)
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: InMemoryObjectStore())
    entity_id = _entity_id(client, key, country)
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: None)

    response = _post_metadata(client, key, entity_id, PAYLOAD)

    assert response.status_code == 503
    assert _claim_count(db_session, entity_id) == 0
