"""The client pages the entries of the registry and puts their decisions; a refused decision raises (D2, step 3)."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

import httpx
import pytest
from discovery_ingest.client import DiscoveryIngestClient, DiscoveryMachineApiError
from discovery_ingest.items.models import EntryDecisionPut, EntryLinkOut
from pydantic import SecretStr

ITEMS_PATH = "/api/v1/discovery/machine/items"
APPROVED = "link-0123456789ab"
TEXT = "Personalausweis"
TEXT_SHA256 = hashlib.sha256(TEXT.encode("utf-8")).hexdigest()
CANDIDATES = hashlib.sha256(b"candidates").hexdigest()
DOCUMENT = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


def _entry(text_sha256: str, text: str, decision: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return one entry row as the API serves it."""
    return {"text_sha256": text_sha256, "text": text, "service_count": 2, "decision": decision}


def _client(handler: httpx.MockTransport) -> DiscoveryIngestClient:
    return DiscoveryIngestClient("https://redtape.test", SecretStr("machine-key"), transport=handler)


def test_client_pages_entries_and_puts_decisions() -> None:
    """Happy path: the entries come page by page with their cursor, and a decision is sent as its wire body."""
    sent: list[dict[str, Any]] = []
    decision = {"linker_version": APPROVED, "candidates_sha256": CANDIDATES, "outcome": "decided", "attempts": 1}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == f"{ITEMS_PATH}/entries":
            cursor = request.url.params.get("cursor")
            if cursor is None:
                page = {"entries": [_entry(TEXT_SHA256, TEXT)], "approved_linker_version": APPROVED}
                return httpx.Response(200, json={**page, "next_cursor": TEXT_SHA256})
            rest = {"entries": [], "approved_linker_version": APPROVED, "next_cursor": None}
            return httpx.Response(200, json=rest)
        if request.method == "PUT" and request.url.path == f"{ITEMS_PATH}/entries/{TEXT_SHA256}/decision":
            sent.append(json.loads(request.content))
            return httpx.Response(200, json={**decision, "link_count": 1})
        return httpx.Response(404, text=f"unexpected {request.method} {request.url.path}")

    body = EntryDecisionPut(
        linker_version=APPROVED,
        candidates_sha256=CANDIDATES,
        outcome="decided",
        attempts=1,
        links=[EntryLinkOut(document_id=DOCUMENT, finder_model="finder", confirmer_model="confirmer")],
    )
    with _client(httpx.MockTransport(handler)) as client:
        first = client.items.entries_page(cursor=None, limit=1)
        second = client.items.entries_page(cursor=first.next_cursor, limit=1)
        answer = client.items.put_decision(TEXT_SHA256, body)

    assert [entry.text for entry in first.entries] == [TEXT]
    assert first.approved_linker_version == APPROVED
    assert first.next_cursor == TEXT_SHA256
    assert second.entries == []
    assert second.next_cursor is None
    assert answer.outcome == "decided"
    assert answer.link_count == 1
    assert sent == [
        {
            "linker_version": APPROVED,
            "candidates_sha256": CANDIDATES,
            "outcome": "decided",
            "attempts": 1,
            "links": [{"document_id": str(DOCUMENT), "finder_model": "finder", "confirmer_model": "confirmer"}],
        }
    ]


@pytest.mark.parametrize("status", [404, 409, 422])
def test_client_raises_on_a_refused_decision(status: int) -> None:
    """Negative path: a refused decision raises the machine API error with its status, and no answer is returned."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"detail": "refused"})

    body = EntryDecisionPut(linker_version=APPROVED, candidates_sha256=CANDIDATES, outcome="invalid", attempts=1)
    with _client(httpx.MockTransport(handler)) as client, pytest.raises(DiscoveryMachineApiError) as raised:
        client.items.put_decision(TEXT_SHA256, body)

    assert raised.value.status_code == status


def test_client_lists_the_registry_items_with_their_kind() -> None:
    """Happy path: the registry comes back as its items, each with its id, its name and its kind."""
    document = {"id": str(DOCUMENT), "name": "Personalausweis", "item_kind": "document"}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == f"{ITEMS_PATH}/registry":
            return httpx.Response(200, json={"items": [document]})
        return httpx.Response(404, text=f"unexpected {request.method} {request.url.path}")

    with _client(httpx.MockTransport(handler)) as client:
        listed = client.items.registry()

    assert [(item.id, item.name, item.item_kind) for item in listed.items] == [
        (DOCUMENT, "Personalausweis", "document")
    ]


def test_client_raises_on_a_refused_registry_read() -> None:
    """Negative path: a refused registry read raises the machine API error, and no items are returned."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": "refused"})

    with _client(httpx.MockTransport(handler)) as client, pytest.raises(DiscoveryMachineApiError) as raised:
        client.items.registry()

    assert raised.value.status_code == 401
