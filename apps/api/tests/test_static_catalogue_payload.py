"""Catalogue batch upserts write the source record and the description to the object store and keep their pointers (S2)."""

from __future__ import annotations

from collections.abc import Iterator

import app.features.discovery.dependencies as discovery_dependencies
import pytest
from app.models.discovery import CatalogueService
from app.models.jurisdiction import Jurisdiction
from app.shared.object_store import (
    InMemoryObjectStore,
    MeteredObjectStore,
    ObjectStoreMeter,
    ObjectStoreUnavailableError,
    noop_meter,
)
from app.shared.static_content import canonical_json, content_sha256
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_discovery_machine_api import BATCH_URL, _batch_item, _issue_key
from test_discovery_machine_api import client as client  # noqa: F401
from test_discovery_machine_api import country as country  # noqa: F401

PAYLOAD: dict[str, object] = {"id": "svc-42", "fim_id": "99154021000000", "details": [{"title": "Antrag"}]}
DESCRIPTION: dict[str, str] = {"de": "Kurzbeschreibung"}


class RecordingStore(InMemoryObjectStore):
    """An in-memory store that records each put and refuses every put while ``refuse`` is set."""

    def __init__(self) -> None:
        """Start empty and accepting puts."""
        super().__init__()
        self.puts: list[str] = []
        self.refuse = False

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Record ``key`` and store ``data``, or raise :class:`ObjectStoreUnavailableError` while refusing."""
        if self.refuse:
            raise ObjectStoreUnavailableError("R2 refused the put")
        self.puts.append(key)
        super().put(key, data, content_type)


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> Iterator[RecordingStore]:
    """Serve one recording store under the ledger meter, as the discovery routes resolve ``object_store``."""
    recording = RecordingStore()

    def metered(meter: ObjectStoreMeter = noop_meter) -> MeteredObjectStore:
        return MeteredObjectStore(recording, meter)

    monkeypatch.setattr(discovery_dependencies, "get_object_store", metered)
    yield recording


def _batch(country: Jurisdiction, **overrides: object) -> dict[str, object]:
    return {"items": [_batch_item(country, **overrides)]}


def _row(db_session: Session) -> CatalogueService:
    return db_session.scalars(select(CatalogueService).where(CatalogueService.external_id == "svc-42")).one()


def _state(row: CatalogueService) -> tuple[object, ...]:
    return (
        row.title_i18n,
        row.description_i18n,
        row.raw_payload,
        row.steckbrief_key,
        row.raw_payload_storage_key,
        row.raw_payload_sha256,
        row.raw_payload_size_bytes,
        row.description_storage_key,
        row.description_sha256,
        row.description_size_bytes,
    )


def test_batch_upsert_writes_blob_pointer_and_steckbrief_key(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    store: RecordingStore,
) -> None:
    key = _issue_key(db_session)
    response = client.post(
        BATCH_URL,
        json=_batch(country, raw_payload=PAYLOAD, description_i18n=DESCRIPTION),
        headers={"X-API-Key": key},
    )

    assert response.status_code == 201
    row = _row(db_session)
    payload_bytes = canonical_json(PAYLOAD)
    payload_digest = content_sha256(payload_bytes)
    assert row.raw_payload_storage_key == f"catalogue-payload/v1/{row.id}/{payload_digest}.json"
    assert row.raw_payload_sha256 == payload_digest
    assert row.raw_payload_size_bytes == len(payload_bytes)
    assert store.get(row.raw_payload_storage_key) == payload_bytes

    description_bytes = canonical_json(DESCRIPTION)
    description_digest = content_sha256(description_bytes)
    assert row.description_storage_key == f"catalogue-description/v1/{row.id}/{description_digest}.json"
    assert row.description_sha256 == description_digest
    assert row.description_size_bytes == len(description_bytes)
    assert store.get(row.description_storage_key) == description_bytes

    assert row.steckbrief_key == "99154021000000"


def test_unchanged_payload_skips_put(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    store: RecordingStore,
) -> None:
    key = _issue_key(db_session)
    headers = {"X-API-Key": key}
    body = _batch(country, raw_payload=PAYLOAD, description_i18n=DESCRIPTION)
    assert client.post(BATCH_URL, json=body, headers=headers).status_code == 201
    first_puts = list(store.puts)
    assert len(first_puts) == 2
    first_key = _row(db_session).raw_payload_storage_key

    assert client.post(BATCH_URL, json=body, headers=headers).status_code == 201
    assert store.puts == first_puts

    # A changed payload is a new object under a new key; the old object stays until the sweep removes it.
    changed = _batch(country, raw_payload={**PAYLOAD, "title": "neu"}, description_i18n=DESCRIPTION)
    assert client.post(BATCH_URL, json=changed, headers=headers).status_code == 201
    assert len(store.puts) == len(first_puts) + 1
    assert _row(db_session).raw_payload_storage_key != first_key
    assert first_key in store.stored_keys()


def test_batch_upsert_answers_503_and_keeps_row_when_store_unavailable(
    client: TestClient[Litestar],
    db_session: Session,
    country: Jurisdiction,
    store: RecordingStore,
) -> None:
    key = _issue_key(db_session)
    headers = {"X-API-Key": key}
    created = client.post(
        BATCH_URL,
        json=_batch(country, raw_payload=PAYLOAD, description_i18n=DESCRIPTION),
        headers=headers,
    )
    assert created.status_code == 201
    row = _row(db_session)
    before = _state(row)

    store.refuse = True
    refused = client.post(
        BATCH_URL,
        json=_batch(
            country,
            raw_payload={**PAYLOAD, "title": "neu"},
            title_i18n={"de": "Neu"},
            description_i18n={"de": "Neu"},
        ),
        headers=headers,
    )

    assert refused.status_code == 503
    db_session.refresh(row)
    assert _state(row) == before
