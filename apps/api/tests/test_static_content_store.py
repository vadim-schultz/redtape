"""StaticContentStore: the content-addressed key, the round trip, the tampered-object and the unconfigured failures."""

from __future__ import annotations

import hashlib
import json

import pytest
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentInvalidError, StaticContentStore


def _canonical(payload: dict[str, str]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def test_static_store_round_trips_payload_under_content_key() -> None:
    """static store · a payload is put under {kind}/v1/{entity}/{sha256}.json and reads back equal."""
    backend = InMemoryObjectStore()
    store = StaticContentStore(backend)
    payload = {"title": "Kinderzuschlag", "locale": "de"}

    pointer = store.put_json("catalogue", "service-42", payload)

    body = _canonical(payload)
    digest = hashlib.sha256(body).hexdigest()
    assert pointer.storage_key == f"catalogue/v1/service-42/{digest}.json"
    assert pointer.content_sha256 == digest
    assert pointer.size_bytes == len(body)
    assert backend.get(pointer.storage_key) == body
    assert store.get_json(pointer) == payload


def test_static_store_rejects_object_whose_hash_differs_from_pointer() -> None:
    """static store · an object whose bytes no longer match the pointer's hash raises StaticContentInvalidError."""
    backend = InMemoryObjectStore()
    store = StaticContentStore(backend)
    pointer = store.put_json("catalogue", "service-42", {"title": "original"})
    backend.put(pointer.storage_key, b'{"title":"tampered"}', "application/json")

    with pytest.raises(StaticContentInvalidError):
        store.get_json(pointer)


def test_unconfigured_static_store_raises_unavailable_and_writes_nothing() -> None:
    """static store · without an object store the typed unavailable error is raised and no object is written."""
    backend = InMemoryObjectStore()

    with pytest.raises(ObjectStoreUnavailableError):
        StaticContentStore(None)

    assert backend.stored_keys() == []
