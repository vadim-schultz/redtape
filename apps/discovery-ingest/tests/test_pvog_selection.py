"""PVOG run selection · one state by its abbreviation, a refused unknown land, and a run with no scope."""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import pytest
from discovery_ingest.cli import main
from discovery_ingest.pvog.client import V7Query, _build_v7_url

from crosswalk_fakes import VOCABULARY

DISCOVERY_BASE = "https://redtape.test"
PVOG_BASE = "https://pvog.fitko.net/suchdienst/api"
BY_ARS = "091620000000"
BY_JURISDICTION = uuid.UUID("22222222-2222-2222-2222-222222222209")
_REAL_HTTPX_CLIENT = httpx.Client
BY_ROW = {"id": "LB-BY-1", "title": "Bayern", "leikakeys": ["99001040001000"], "arsFederalstate": ["09"]}
FEDERAL_ROW = {"id": "LB-DE-1", "title": "Bund", "leikakeys": ["99000000000001"], "arsFederalstate": ["00"]}


def _url(personal_matter: str, *, facades: bool, page: int | None = None) -> str:
    """Return the v7 URL of one bootstrap or search request for the Bavarian ARS."""
    return _build_v7_url(PVOG_BASE, BY_ARS, V7Query(personal_matter, facades=facades, page=page))


def _run(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    *,
    state_ids: dict[str, str] | None = None,
) -> tuple[int, list[str], str, list[str], list[dict[str, Any]]]:
    """Run ``pvog run`` with ``args`` and return its exit code, stdout lines, stderr, PVOG requests and posted items."""
    monkeypatch.setenv("DISCOVERY_API_URL", DISCOVERY_BASE)
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("PVOG_API_BASE_URL", PVOG_BASE)
    monkeypatch.setenv("PVOG_REQUEST_INTERVAL_SECONDS", "0")
    monkeypatch.delenv("STATE_JURISDICTION_IDS", raising=False)
    if state_ids is not None:
        monkeypatch.setenv("STATE_JURISDICTION_IDS", json.dumps(state_ids))
    pages = {
        _url("Geburt", facades=True): {"facades": {"personalMatters": [{"code": "LEAF", "label": "Leaf"}]}},
        _url("LEAF", facades=False, page=0): {"serviceDescriptions": {"content": [BY_ROW, FEDERAL_ROW], "last": True}},
    }
    requested: list[str] = []
    posted: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/taxonomy"):
            return httpx.Response(200, json=VOCABULARY)
        if request.url.host == "redtape.test":
            posted.extend(json.loads(request.content.decode()).get("items", []))
            return httpx.Response(201, json={"items": []})
        requested.append(str(request.url))
        body = pages.get(str(request.url))
        return httpx.Response(404) if body is None else httpx.Response(200, json=body)

    transport = httpx.MockTransport(handler)

    def client_factory(**kwargs: Any) -> httpx.Client:
        kwargs["transport"] = transport
        return _REAL_HTTPX_CLIENT(**kwargs)

    monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", client_factory)
    monkeypatch.setattr("discovery_ingest.pvog.transport.httpx.Client", client_factory)
    exit_code = main(["pvog", "run", *args])
    captured = capsys.readouterr()
    return exit_code, captured.out.splitlines(), captured.err, requested, posted


def test_pvog_cli_land_by_crawls_munich_and_posts_state_ids(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run selection · happy: --land BY reads only the Bavarian ARS, posts its own row under its state id, and reports scope=BY."""
    exit_code, lines, _err, requested, posted = _run(
        monkeypatch, capsys, ["--land", "BY"], state_ids={"09": str(BY_JURISDICTION)}
    )

    assert exit_code == 0
    assert requested and all(f"/{BY_ARS}?" in url for url in requested)
    assert "pvog run: scope=BY status=ok pages_fetched=2 rows_posted=1 rows_skipped=0 truncated=false" in lines
    assert [item["external_id"] for item in posted] == ["pvog:09:lb:LB-BY-1"]
    assert posted[0]["jurisdiction_id"] == str(BY_JURISDICTION)


def test_pvog_cli_unknown_land_exits_2_and_sends_no_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run selection · negative: an unknown land exits 2, names the valid values with BY and all, and sends no request."""
    exit_code, _lines, err, requested, _posted = _run(monkeypatch, capsys, ["--land", "XX"])

    assert exit_code == 2
    assert requested == []
    assert "BY" in err and "all" in err and "XX" in err


def test_pvog_run_without_a_scope_exits_2_and_sends_no_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run selection · guard: a run with neither --jurisdiction-id nor --land exits 2 and sends no request."""
    exit_code, _lines, _err, requested, _posted = _run(monkeypatch, capsys, [])

    assert exit_code == 2
    assert requested == []
