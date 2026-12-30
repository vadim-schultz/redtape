"""The drain workflow: a bounded job that waits for the API, then drains the queue kinds it names (chapter 16)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "discovery-drain.yml"


@pytest.fixture(scope="module")
def job() -> dict[str, Any]:
    document = yaml.safe_load(WORKFLOW.read_text())
    assert isinstance(document, dict)
    return document["jobs"]["drain"]


def _index(steps: list[dict[str, Any]], needle: str) -> int:
    matches = [i for i, step in enumerate(steps) if needle in str(step.get("run", ""))]
    assert len(matches) == 1, f"expected one step running {needle!r}"
    return matches[0]


def test_the_job_keeps_its_timeout(job: dict[str, Any]) -> None:
    assert job["timeout-minutes"] == 30


def test_the_drain_runs_after_the_health_wait(job: dict[str, Any]) -> None:
    steps = job["steps"]

    assert _index(steps, "wait_for_api") < _index(steps, "worker drain")


def test_the_existing_inputs_and_drain_arguments_are_unchanged() -> None:
    document = yaml.safe_load(WORKFLOW.read_text())
    inputs = document[True]["workflow_dispatch"]["inputs"]

    assert set(inputs) == {"max_tasks", "max_batches", "time_budget_seconds", "kinds"}
    assert inputs["kinds"]["default"] == "fetch_url,enrich_metadata,harvest_payload"
