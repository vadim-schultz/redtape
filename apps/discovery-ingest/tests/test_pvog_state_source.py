"""PVOG state source · one state's walk keeps only that state's rows, and a state without rows posts nothing."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import httpx
import pytest
from discovery_ingest.catalogue_scope import STATE_SCOPES, Land
from discovery_ingest.operations.catalogue import NothingToIngest, ingest
from discovery_ingest.operations.pvog_source import PvogSource, PvogSourceSettings
from discovery_ingest.pvog.client import PvogClient
from discovery_ingest.pvog.targets import StateTarget

from pvog_pacing import NO_PAUSE

FIXTURE = Path(__file__).parent / "fixtures" / "pvog" / "v7_page_state_mixed.json"
BASE = "https://pvog.fitko.net/suchdienst/api"
BY_JURISDICTION = uuid.UUID("22222222-2222-2222-2222-222222222209")
SN_JURISDICTION = uuid.UUID("22222222-2222-2222-2222-222222222214")
FACADES = {"facades": {"personalMatters": [{"code": "LEAF", "label": "Leaf"}]}}


class _Catalogue:
    """Record every batch the source posts."""

    def __init__(self) -> None:
        """Start with no batch posted."""
        self.posted: list[list[object]] = []

    def upsert_batches(self, items: list[object]) -> None:
        """Record one posted batch."""
        self.posted.append(list(items))


class _Api:
    """The ingest client seam that ``ingest`` posts to."""

    def __init__(self) -> None:
        """Hold a catalogue recorder."""
        self.catalogue = _Catalogue()


def _client(requested: list[str]) -> PvogClient:
    """Return a PVOG client that serves the facades tree and the mixed page for any ARS, and records each URL."""
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        body = FACADES if "facades=true" in str(request.url) else fixture
        return httpx.Response(200, json=body)

    return PvogClient(BASE, pacing=NO_PAUSE, http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_pvog_state_source_posts_only_that_states_rows() -> None:
    """PVOG state source · happy: the Bavarian walk names the Bavarian ARS, and its batch holds the two Bavarian rows under the state jurisdiction."""
    requested: list[str] = []
    target = StateTarget(BY_JURISDICTION, STATE_SCOPES[Land.BY])
    source = PvogSource(
        _client(requested), target, PvogSourceSettings(max_pages=None, mapping_version="category-contract-v1")
    )

    [batch] = list(source.batches())

    assert requested and all("/091620000000?" in url for url in requested)
    assert [item.external_id for item in batch.items] == ["pvog:09:lb:LB-BY-1", "pvog:09:lb:LB-BY-2"]
    assert all(item.jurisdiction_id == BY_JURISDICTION for item in batch.items)
    assert batch.skipped == []


def test_pvog_state_source_posts_nothing_when_no_row_is_that_states() -> None:
    """PVOG state source · negative: a state with no row in its walk raises NothingToIngest and posts no batch."""
    api = _Api()
    target = StateTarget(SN_JURISDICTION, STATE_SCOPES[Land.SN])
    source = PvogSource(_client([]), target, PvogSourceSettings(max_pages=None, mapping_version="category-contract-v1"))

    with pytest.raises(NothingToIngest):
        ingest(source, api)

    assert api.catalogue.posted == []
