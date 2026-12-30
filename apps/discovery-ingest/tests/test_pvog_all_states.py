"""PVOG run for all states · each of the sixteen states is posted under its own jurisdiction, and one failure does not stop the rest."""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import pytest
from discovery_ingest.catalogue_scope import STATE_SCOPES
from discovery_ingest.cli import main

from crosswalk_fakes import VOCABULARY

DISCOVERY_BASE = "https://redtape.test"
PVOG_BASE = "https://pvog.fitko.net/suchdienst/api"
_REAL_HTTPX_CLIENT = httpx.Client
CODES = [scope.code for scope in STATE_SCOPES.values()]
STATE_IDS = {code: str(uuid.UUID(int=index + 1)) for index, code in enumerate(CODES)}


def _state_row(code: str) -> dict[str, object]:
    """Return one service row of the state with ``code``, with the LeiKa key that every state shares."""
    return {
        "id": f"LB-{code}",
        "title": f"Land {code}",
        "leikakeys": ["99001040001000"],
        "arsFederalstate": [code],
    }


def _run_all(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    args: list[str],
    state_ids: dict[str, str],
    fail_ars: frozenset[str] = frozenset(),
    timeout_code: str | None = None,
) -> tuple[int, list[str], str, list[str], list[dict[str, Any]], int]:
    """Run ``pvog run`` with ``args``; return exit code, stdout lines, stderr, PVOG requests, posted items and taxonomy calls."""
    monkeypatch.setenv("DISCOVERY_API_URL", DISCOVERY_BASE)
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("PVOG_API_BASE_URL", PVOG_BASE)
    monkeypatch.setenv("PVOG_REQUEST_INTERVAL_SECONDS", "0")
    monkeypatch.setenv("STATE_JURISDICTION_IDS", json.dumps(state_ids))
    requested: list[str] = []
    posted: list[dict[str, Any]] = []
    taxonomy_calls = [0]

    def pvog(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        ars = request.url.path.rsplit("/", 1)[-1]
        if ars in fail_ars:
            return httpx.Response(500)
        if "facades=true" in str(request.url):
            return httpx.Response(200, json={"facades": {"personalMatters": [{"code": "LEAF", "label": "Leaf"}]}})
        code = ars[:2]
        return httpx.Response(200, json={"serviceDescriptions": {"content": [_state_row(code)], "last": True}})

    def discovery(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/taxonomy"):
            taxonomy_calls[0] += 1
            return httpx.Response(200, json=VOCABULARY)
        items = json.loads(request.content.decode()).get("items", [])
        if timeout_code is not None and any(item["external_id"].startswith(f"pvog:{timeout_code}:") for item in items):
            raise httpx.ReadTimeout("timed out", request=request)
        posted.extend(items)
        return httpx.Response(201, json={"items": []})

    def handler(request: httpx.Request) -> httpx.Response:
        return discovery(request) if request.url.host == "redtape.test" else pvog(request)

    transport = httpx.MockTransport(handler)

    def client_factory(**kwargs: Any) -> httpx.Client:
        kwargs["transport"] = transport
        return _REAL_HTTPX_CLIENT(**kwargs)

    monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", client_factory)
    monkeypatch.setattr("discovery_ingest.pvog.transport.httpx.Client", client_factory)
    exit_code = main(["pvog", "run", *args])
    captured = capsys.readouterr()
    return exit_code, captured.out.splitlines(), captured.err, requested, posted, taxonomy_calls[0]


def test_pvog_cli_land_all_posts_each_state_under_its_jurisdiction(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run for all states · happy: sixteen states post sixteen batches under sixteen jurisdiction ids, report sixteen ok lines, and exit 0."""
    exit_code, lines, _err, _requested, posted, taxonomy_calls = _run_all(
        monkeypatch, capsys, args=["--land", "all"], state_ids=STATE_IDS
    )

    assert exit_code == 0
    assert len({item["jurisdiction_id"] for item in posted}) == 16
    assert len(posted) == 16
    assert {item["external_id"] for item in posted} == {f"pvog:{code}:lb:LB-{code}" for code in CODES}
    reports = [line for line in lines if line.startswith("pvog run: scope=")]
    assert len(reports) == 16 and all("status=ok" in line for line in reports)
    assert taxonomy_calls == 1


def test_pvog_cli_land_all_goes_on_after_a_state_fails_and_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run for all states · negative: a PVOG 500 for one state and a timed-out post for another each report status=failed, the other fourteen are posted, and the run exits 1."""
    exit_code, lines, err, _requested, posted, _taxonomy = _run_all(
        monkeypatch,
        capsys,
        args=["--land", "all"],
        state_ids=STATE_IDS,
        fail_ars=frozenset({"091620000000"}),
        timeout_code="05",
    )

    assert exit_code == 1
    assert len(posted) == 14
    failed = [line for line in lines if "status=failed" in line]
    assert len(failed) == 2
    assert any("scope=BY" in line for line in failed)
    assert any("scope=NW" in line for line in failed)
    assert err.strip() != ""


def test_pvog_cli_land_all_with_a_missing_state_id_exits_2_and_sends_no_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run for all states · negative: a state-id map without one of the sixteen codes exits 2 and sends no request."""
    partial = {code: value for code, value in STATE_IDS.items() if code != "09"}

    exit_code, _lines, err, requested, posted, _taxonomy = _run_all(
        monkeypatch, capsys, args=["--land", "all"], state_ids=partial
    )

    assert exit_code == 2
    assert "09" in err
    assert requested == []
    assert posted == []


def test_pvog_cli_land_all_rejects_a_jurisdiction_id_and_sends_no_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG run for all states · negative: --jurisdiction-id is for the federal crawl, so --land all with it exits 2 and sends no request."""
    exit_code, _lines, err, requested, posted, _taxonomy = _run_all(
        monkeypatch,
        capsys,
        args=["--land", "all", "--jurisdiction-id", str(uuid.UUID(int=99))],
        state_ids=STATE_IDS,
    )

    assert exit_code == 2
    assert "--jurisdiction-id" in err
    assert requested == []
    assert posted == []
