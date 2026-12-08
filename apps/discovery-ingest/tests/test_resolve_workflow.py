"""The discovery-resolve workflow: the schedule runs only when DISCOVERY_RESOLVE_SCHEDULE is enabled; the model comes from RESOLVE_LLM_MODEL."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

PATH = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "discovery-resolve.yml"
SUMMARY_CHECK = "python -m discovery_ingest.cli.resolve summary --require-pending"
DRAIN = "python -m discovery_ingest.cli.resolve drain"
SECRETS = {"DISCOVERY_API_URL", "DISCOVERY_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_API_TOKEN"}


def _runs(condition: str, *, event: str, variables: dict[str, str]) -> bool:
    """Evaluate a job ``if`` made of ``||``-joined ``lhs == 'value'`` clauses over the event name and the repository variables."""
    context = {"github.event_name": event, **{f"vars.{name}": value for name, value in variables.items()}}
    for clause in condition.split("||"):
        lhs, _, rhs = clause.partition("==")
        if context.get(lhs.strip()) == rhs.strip().strip("'"):
            return True
    return False


@pytest.fixture(scope="module")
def document() -> dict[Any, Any]:
    loaded = yaml.safe_load(PATH.read_text())
    assert isinstance(loaded, dict)
    return loaded


@pytest.fixture(scope="module")
def job(document: dict[Any, Any]) -> dict[str, Any]:
    drain = document["jobs"]["drain"]
    assert isinstance(drain, dict)
    return drain


def test_schedule_runs_when_enabled(document: dict[Any, Any], job: dict[str, Any]) -> None:
    """workflow · a scheduled run starts the drain when DISCOVERY_RESOLVE_SCHEDULE is enabled, and the cron is present."""
    assert document[True]["schedule"]
    assert _runs(job["if"], event="schedule", variables={"DISCOVERY_RESOLVE_SCHEDULE": "enabled"})


def test_schedule_is_skipped_when_variable_unset(job: dict[str, Any]) -> None:
    """workflow · a scheduled run is skipped while DISCOVERY_RESOLVE_SCHEDULE is unset, the default, or set to anything else."""
    assert not _runs(job["if"], event="schedule", variables={})
    assert not _runs(job["if"], event="schedule", variables={"DISCOVERY_RESOLVE_SCHEDULE": "disabled"})


def test_the_model_comes_from_the_resolve_variable_and_no_secret_is_echoed(job: dict[str, Any]) -> None:
    """workflow · RESOLVE_LLM_MODEL is read from the repository variable; the four secrets reach the job; no step prints them."""
    env = job["env"]
    assert env["RESOLVE_LLM_MODEL"] == "${{ vars.RESOLVE_LLM_MODEL }}"
    assert {name for name, value in env.items() if "secrets." in str(value)} == SECRETS
    for step in job["steps"]:
        run = str(step.get("run", ""))
        assert not re.search(r"echo[^\n]*\$\{?(CLOUDFLARE_AI_API_TOKEN|DISCOVERY_API_KEY)", run)


def test_the_queue_is_checked_before_the_drain_and_the_job_skips_when_nothing_is_ready(job: dict[str, Any]) -> None:
    """workflow · the summary precheck sits before the drain, sets skip when nothing is ready, and gates the later steps."""
    steps = job["steps"]
    summary = next(i for i, step in enumerate(steps) if SUMMARY_CHECK in str(step.get("run", "")))
    drain = next(i for i, step in enumerate(steps) if DRAIN in str(step.get("run", "")))

    assert summary < drain
    assert "skip=true" in steps[summary]["run"]
    assert "steps.queue.outputs.skip" in steps[drain]["if"]
