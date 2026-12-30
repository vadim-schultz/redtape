"""PVOG crawl report · each run prints one line with its scope, status, pages and rows, and whether a page cap cut it."""

from __future__ import annotations

import uuid
from typing import Any

import httpx
import pytest
from discovery_ingest.cli import main
from discovery_ingest.pvog.client import V7Query, _build_v7_url

from crosswalk_fakes import VOCABULARY

DISCOVERY_BASE = "https://redtape.test"
PVOG_BASE = "https://pvog.fitko.net/suchdienst/api"
FEDERAL_ARS = "000000000000"
FEDERAL_JURISDICTION = uuid.UUID("11111111-1111-1111-1111-111111111101")
_REAL_HTTPX_CLIENT = httpx.Client
LEAF_ROW = {"id": "LB-REPORT-1", "title": "Report row", "leikakeys": ["99001040001000"]}


def _url(personal_matter: str, *, facades: bool, page: int | None = None) -> str:
    """Return the v7 URL of one bootstrap or search request for the federal scope."""
    return _build_v7_url(PVOG_BASE, FEDERAL_ARS, V7Query(personal_matter, facades=facades, page=page))


def _facades(*codes: str) -> dict[str, object]:
    """Return a bootstrap page whose personal matter tree holds ``codes`` as leaves."""
    return {"facades": {"personalMatters": [{"code": code, "label": code} for code in codes]}}


def _page(*rows: dict[str, object], last: bool = True) -> dict[str, object]:
    """Return one search page holding ``rows``."""
    return {"serviceDescriptions": {"content": list(rows), "last": last}}


def _run(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    pvog_pages: dict[str, dict[str, object]],
    extra_args: list[str] | None = None,
    pvog_status: int | None = None,
) -> tuple[int, list[str], str]:
    """Run ``pvog run`` against the PVOG pages and return the exit code, the stdout lines and the stderr."""
    monkeypatch.setenv("DISCOVERY_API_URL", DISCOVERY_BASE)
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("PVOG_API_BASE_URL", PVOG_BASE)
    monkeypatch.setenv("PVOG_REQUEST_INTERVAL_SECONDS", "0")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/taxonomy"):
            return httpx.Response(200, json=VOCABULARY)
        if request.url.host == "redtape.test":
            return httpx.Response(201, json={"items": []})
        if pvog_status is not None:
            return httpx.Response(pvog_status)
        body = pvog_pages.get(str(request.url))
        return httpx.Response(404) if body is None else httpx.Response(200, json=body)

    transport = httpx.MockTransport(handler)

    def client_factory(**kwargs: Any) -> httpx.Client:
        kwargs["transport"] = transport
        return _REAL_HTTPX_CLIENT(**kwargs)

    monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", client_factory)
    monkeypatch.setattr("discovery_ingest.pvog.transport.httpx.Client", client_factory)
    exit_code = main(["pvog", "run", "--jurisdiction-id", str(FEDERAL_JURISDICTION), *(extra_args or [])])
    captured = capsys.readouterr()
    return exit_code, captured.out.splitlines(), captured.err


def test_pvog_cli_run_reports_a_complete_crawl(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG crawl report · happy: a crawl that walks every page prints its line with truncated=false and exits 0."""
    pages = {
        _url("Geburt", facades=True): _facades("LEAF_A"),
        _url("LEAF_A", facades=False, page=0): _page(LEAF_ROW),
    }

    exit_code, lines, _err = _run(monkeypatch, capsys, pvog_pages=pages)

    assert exit_code == 0
    assert "pvog run: scope=DE status=ok pages_fetched=2 rows_posted=1 rows_skipped=0 truncated=false" in lines


def test_pvog_cli_run_reports_truncated_when_max_pages_stops_the_walk(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG crawl report · negative: a page cap that stops the walk before the second leaf prints truncated=true and exits 0."""
    pages = {
        _url("Geburt", facades=True): _facades("LEAF_A", "LEAF_B"),
        _url("LEAF_A", facades=False, page=0): _page(LEAF_ROW),
        _url("LEAF_B", facades=False, page=0): _page(LEAF_ROW),
    }

    exit_code, lines, _err = _run(monkeypatch, capsys, pvog_pages=pages, extra_args=["--max-pages", "2"])

    assert exit_code == 0
    assert "pvog run: scope=DE status=ok pages_fetched=2 rows_posted=1 rows_skipped=0 truncated=true" in lines


def test_pvog_cli_failed_crawl_reports_status_failed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PVOG crawl report · negative: a PVOG 500 on the first request prints status=failed, exits 1 and keeps the message."""
    exit_code, lines, err = _run(monkeypatch, capsys, pvog_pages={}, pvog_status=500)

    assert exit_code == 1
    assert "pvog run: scope=DE status=failed pages_fetched=0 truncated=false" in lines
    assert "PVOG Suchdienst HTTP 500" in err
