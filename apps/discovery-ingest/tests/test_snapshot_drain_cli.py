"""translate drain --unit snapshot and translate summary --unit snapshot: the bounds, the Workers AI settings, the counts,
and the neurons the real adapter reports as billed."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from discovery_ingest.cli import main

from llm_transport import ACCOUNT_ID, TOKEN, success
from snapshot_fakes import SnapshotApi, page_html, snapshot_task
from translate_fakes import API_KEY

EXIT_USAGE = 2
EXIT_SKIP = 3
PAGE_NEURONS = 1234.0


def _answer(request: httpx.Request) -> httpx.Response:
    """Answer each unit of the prompt as itself behind a locale tag, and report the neurons the answer used."""
    units = json.loads(json.loads(request.content)["messages"][-1]["content"])["units"]
    body = {"units": [{"key": unit["key"], "title": f"[xx] {unit['title']}", "description": ""} for unit in units]}
    return success(body, {"prompt_tokens": 100, "completion_tokens": 60, "neurons": PAGE_NEURONS})


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", API_KEY)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", TOKEN)
    monkeypatch.setenv("TRANSLATION_ENGINE", "llm")
    monkeypatch.setenv("LLM_MODEL", "@cf/qwen/qwen3-30b-a3b-fp8")
    monkeypatch.setattr("discovery_ingest.operations.snapshot_drain.SNAPSHOT_MIN_INTERVAL_SECONDS", 0.0)
    yield


def test_a_snapshot_drain_translates_every_page_and_calls_no_budget_route(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate drain · the page drain translates each ready page and calls no budget route."""
    api = SnapshotApi([snapshot_task(0, "en")], {0: page_html()})
    api.install(monkeypatch, _answer)

    code = main(["translate", "drain", "--unit", "snapshot", "--max-tasks", "5", "--max-batches", "2"])

    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert (report["completed"], report["neurons_used"], report["stop_reason"]) == (1, PAGE_NEURONS, "queue_empty")
    assert not any("/budgets" in path for path in api.paths)


def test_drain_unit_snapshot_refuses_more_than_five_pages_a_claim_before_any_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate drain · --unit snapshot takes at most five pages a claim; a larger value exits 2 before any request."""
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})
    api.install(monkeypatch)

    code = main(["translate", "drain", "--unit", "snapshot", "--max-tasks", "10"])

    captured = capsys.readouterr()
    assert code == EXIT_USAGE and "between 1 and 5" in captured.err
    assert api.paths == []


def test_drain_unit_snapshot_without_cloudflare_credentials_exits_2_naming_only_the_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate drain · a missing Workers AI token exits 2 before any request, naming the variable and never its value."""
    monkeypatch.delenv("CLOUDFLARE_AI_API_TOKEN")
    api = SnapshotApi([snapshot_task(0)], {0: page_html()})
    api.install(monkeypatch)

    code = main(["translate", "drain", "--unit", "snapshot", "--max-tasks", "5"])

    captured = capsys.readouterr()
    assert code == EXIT_USAGE and "CLOUDFLARE_AI_API_TOKEN" in captured.err
    assert TOKEN not in captured.out + captured.err and api.paths == []


def test_drain_an_unknown_unit_is_a_usage_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """translate drain · --unit takes card or snapshot only; anything else is a usage error."""
    SnapshotApi([], {}).install(monkeypatch)

    assert main(["translate", "drain", "--unit", "bogus"]) == EXIT_USAGE


def test_summary_unit_snapshot_counts_snapshot_tasks_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate summary · --unit snapshot counts the page queue and never asks for the card queue."""
    api = SnapshotApi([snapshot_task(0), snapshot_task(1)], {})
    api.install(monkeypatch)

    code = main(["translate", "summary", "--unit", "snapshot"])

    data = json.loads(capsys.readouterr().out)
    assert code == 0 and data["pending_ready"] == 2
    assert [row["locale"] for row in data["locales"]] == ["en"]
    assert any(path.endswith("/snapshots/summary") for path in api.paths)
    assert not any(path.endswith("/translations/summary") for path in api.paths)


def test_summary_unit_snapshot_require_pending_exits_3_when_no_page_is_ready(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate summary · --unit snapshot --require-pending exits 3 when no page is ready, so the workflow skips."""
    SnapshotApi([], {}).install(monkeypatch)

    assert main(["translate", "summary", "--unit", "snapshot", "--require-pending"]) == EXIT_SKIP
    assert "nothing to translate" in capsys.readouterr().err


def test_drain_unit_snapshot_settles_the_neurons_workers_ai_bills_through_the_real_adapter(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """translate drain · the real Workers AI adapter's neurons are the neurons settled; no token is printed."""
    api = SnapshotApi([snapshot_task(0, "en")], {0: page_html()})
    api.install(monkeypatch, _answer)

    code = main(["translate", "drain", "--unit", "snapshot", "--max-tasks", "5", "--max-batches", "2"])

    out = capsys.readouterr().out
    report = json.loads(out)
    assert code == 0
    assert (report["completed"], report["neurons_used"], report["characters_used"]) == (1, PAGE_NEURONS, 0)
    assert api.posted()[0]["engine"] == "llm"
    assert TOKEN not in out and API_KEY not in out
