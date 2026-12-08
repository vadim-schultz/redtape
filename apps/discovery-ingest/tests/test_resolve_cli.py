"""resolve CLI: summary reports the queue and exits 3 when nothing is ready; drain refuses out-of-range bounds before a claim."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from discovery_ingest.cli.resolve.commands import resolve_app

from resolve_fakes import API_BASE, API_KEY, ResolveApi, packet


@pytest.fixture
def cli_api(monkeypatch: pytest.MonkeyPatch) -> ResolveApi:
    """Point the CLI at a resolution machine served by a fake API, through the discovery environment variables."""
    monkeypatch.setenv("DISCOVERY_API_URL", API_BASE)
    monkeypatch.setenv("DISCOVERY_API_KEY", API_KEY)
    return ResolveApi([])


def test_summary_prints_the_queue_and_exits_zero_when_work_is_ready(
    cli_api: ResolveApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """resolve CLI · summary prints the queue as JSON and exits 0 when a packet is ready."""
    cli_api.queue = [packet(0, [0, 1])]
    cli_api.install(monkeypatch)

    result = CliRunner().invoke(resolve_app, ["summary", "--require-pending"])

    assert result.exit_code == 0
    assert json.loads(result.output)["ready"] == 1


def test_summary_exits_three_when_nothing_is_ready(cli_api: ResolveApi, monkeypatch: pytest.MonkeyPatch) -> None:
    """resolve CLI · summary with --require-pending exits 3 when no packet is ready, so the workflow skips the drain."""
    cli_api.install(monkeypatch)

    result = CliRunner().invoke(resolve_app, ["summary", "--require-pending"])

    assert result.exit_code == 3


def test_drain_refuses_a_claim_size_above_the_limit(cli_api: ResolveApi, monkeypatch: pytest.MonkeyPatch) -> None:
    """resolve CLI · drain with --max-tasks above 50 exits 2 and claims nothing."""
    cli_api.install(monkeypatch)

    result = CliRunner().invoke(resolve_app, ["drain", "--max-tasks", "51"])

    assert result.exit_code == 2
    assert cli_api.bodies["claim"] == []
