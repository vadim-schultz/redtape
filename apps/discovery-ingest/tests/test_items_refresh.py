"""``items refresh``: each page is posted with the cursor of the page before, until a page has no next cursor (D4b, step 2)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from discovery_ingest.cli import main

FIRST_CURSOR = str(uuid.UUID(int=1))
_REAL_HTTPX_CLIENT = httpx.Client


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Run in an empty directory with the machine variables set."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")


def _serve(monkeypatch: pytest.MonkeyPatch, handler: Callable[[httpx.Request], httpx.Response]) -> None:
    """Send every machine request of the command to ``handler`` through a mock transport."""

    def factory(**kwargs: object) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_HTTPX_CLIENT(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr("discovery_ingest.client.http_client.httpx.Client", factory)


def test_refresh_command_follows_the_cursor(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Happy path: the second page is asked with the cursor of the first, and the report sums both pages."""
    bodies: list[dict[str, object]] = []
    pages = [
        {"categories": 2, "translation_tasks": 1, "search_texts": 4, "next_cursor": FIRST_CURSOR},
        {"categories": 0, "translation_tasks": 0, "search_texts": 1, "next_cursor": None},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=pages[len(bodies) - 1])

    _serve(monkeypatch, handler)

    code = main(["items", "refresh"])

    assert code == 0
    assert [body["cursor"] for body in bodies] == [None, FIRST_CURSOR]
    report = json.loads(capsys.readouterr().out)
    assert report == {"pages": 2, "categories": 2, "translation_tasks": 1, "search_texts": 5}
