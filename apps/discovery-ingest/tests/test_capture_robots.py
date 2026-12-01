"""The sweep and the post-extraction hook queue a capture only for a page that robots.txt allows (discovery stabilisation C7)."""

from __future__ import annotations

import uuid

import pytest
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.schemas import ClaimedTask
from discovery_ingest.worker.capture_enqueue import enqueue_screenshot_for_mentions, sweep_screenshots

from render_fakes import FakeApi, missing_row, task_json

ALLOWED = "https://portal.example/service/allowed"
REFUSED = "https://portal.example/service/refused"


def _robots_allows(url: str) -> bool:
    return "refused" not in url


def _client(api: FakeApi, monkeypatch: pytest.MonkeyPatch) -> DiscoveryIngestClient:
    return api.client(monkeypatch)


def _capture_targets(api: FakeApi) -> list[object]:
    return [
        body["target_url"] for name, _, body in api.calls if name == "enqueue" and body["kind"] == "capture_screenshot"
    ]


def test_the_sweeper_queues_only_the_pages_robots_allows(monkeypatch: pytest.MonkeyPatch) -> None:
    """sweep · a refused page gets no capture; the allowed page gets one."""
    api = FakeApi([])
    api.missing_screenshots = [missing_row(REFUSED), missing_row(ALLOWED)]

    queued = sweep_screenshots(_client(api, monkeypatch), limit=50, may_capture=_robots_allows)

    assert queued == 1
    assert _capture_targets(api) == [ALLOWED]


def test_the_sweeper_reaches_allowed_pages_behind_refused_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    """sweep · sixty refused pages come first; the sweep still queues the allowed page behind them."""
    api = FakeApi([])
    api.missing_screenshots = [missing_row(f"{REFUSED}/{n}") for n in range(60)] + [missing_row(ALLOWED)]

    queued = sweep_screenshots(_client(api, monkeypatch), limit=1, may_capture=_robots_allows)

    assert queued == 1
    assert _capture_targets(api) == [ALLOWED]


def test_the_sweeper_queues_nothing_when_robots_refuses_every_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """sweep · when robots refuses every page, nothing is queued and the sweep reports zero."""
    api = FakeApi([])
    api.missing_screenshots = [missing_row(REFUSED), missing_row(f"{REFUSED}/2")]

    assert sweep_screenshots(_client(api, monkeypatch), limit=50, may_capture=lambda url: False) == 0
    assert _capture_targets(api) == []


def test_the_extraction_hook_queues_no_capture_for_a_refused_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """hook · a page robots refuses gets no capture from the post-extraction hook, and the hook still reports success."""
    api = FakeApi([])
    task = ClaimedTask.model_validate(task_json(uuid.uuid4(), REFUSED, "llm_extract"))

    assert enqueue_screenshot_for_mentions(_client(api, monkeypatch), task, may_capture=_robots_allows) is True
    assert _capture_targets(api) == []
