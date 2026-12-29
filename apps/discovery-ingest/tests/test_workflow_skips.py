"""A drain step waits for its queue check or its model check only; no workflow calls a budget command (chapter N1)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
NO_MODEL = "steps.model.outputs.skip != 'true'"
EMPTY_QUEUE = "steps.queue.outputs.skip != 'true'"
DRAINS = (
    ("discovery-drain.yml", "drain", "discovery_ingest worker drain", None),
    ("discovery-render.yml", "drain", "discovery_ingest worker drain", None),
    ("discovery-screenshot.yml", "drain", "discovery_ingest worker drain", None),
    ("discovery-llm.yml", "drain", "discovery_ingest worker drain", NO_MODEL),
    ("discovery-embed.yml", "drain", "discovery_ingest embed drain", EMPTY_QUEUE),
    ("discovery-resolve.yml", "drain", "discovery_ingest.cli.resolve drain", EMPTY_QUEUE),
    ("discovery-translate.yml", "drain", "discovery_ingest translate drain --max-tasks", EMPTY_QUEUE),
    ("discovery-translate.yml", "snapshot-drain", "discovery_ingest translate drain --unit snapshot", EMPTY_QUEUE),
)
BUDGET_TRACES = re.compile(r"\bbudget (?:show|report-minutes)\b|steps\.budget|DRAIN_STARTED_AT|QUERY_EMBED_RESERVE")


def _steps(workflow: str, job: str) -> list[dict[str, Any]]:
    document = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return list(document["jobs"][job]["steps"])


@pytest.mark.parametrize(
    ("workflow", "job", "command", "condition"), DRAINS, ids=[f"{name}-{job}" for name, job, _, _ in DRAINS]
)
def test_each_drain_step_depends_only_on_the_queue_and_model_checks(
    workflow: str, job: str, command: str, condition: str | None
) -> None:
    """workflow · the drain step has no condition, or waits for the queue check or the model check."""
    (drain,) = [step for step in _steps(workflow, job) if command in str(step.get("run", ""))]

    assert drain.get("if") == condition


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda path: path.name)
def test_no_workflow_calls_a_budget_command(path: Path) -> None:
    """workflow · no budget check, skip output, start time, minutes report or query reserve is left."""
    assert BUDGET_TRACES.findall(path.read_text(encoding="utf-8")) == []
