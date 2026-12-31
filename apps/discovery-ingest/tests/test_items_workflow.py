"""The discovery-items workflow: gated schedule, ordered build, translate and index jobs, linker settings, no gate report (D4b, step 3)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

PATH = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "discovery-items.yml"
LINK_VARIABLES = ("LINK_FINDER_MODEL", "LINK_CONFIRM_MODEL", "LINK_EMBEDDING_MODEL", "LINK_CONCURRENCY")
SCHEDULE_IF = "github.event_name == 'workflow_dispatch' || vars.DISCOVERY_ITEMS_SCHEDULE == 'enabled'"


@pytest.fixture(scope="module")
def document() -> dict[Any, Any]:
    """Return the parsed workflow document."""
    loaded = yaml.safe_load(PATH.read_text())
    assert isinstance(loaded, dict)
    return loaded


@pytest.fixture(scope="module")
def build(document: dict[Any, Any]) -> dict[str, Any]:
    """Return the build job, which names, links, describes and refreshes the items."""
    job = document["jobs"]["build"]
    assert isinstance(job, dict)
    return job


def _step(job: dict[str, Any], needle: str) -> dict[str, Any]:
    """Return the one step of ``job`` whose command or name contains ``needle``."""
    matches = [
        step for step in job["steps"] if needle in str(step.get("run", "")) or needle in str(step.get("name", ""))
    ]
    assert len(matches) == 1, f"expected one step running {needle!r}"
    return matches[0]


def _index(job: dict[str, Any], needle: str) -> int:
    """Return the position of the one step of ``job`` whose command contains ``needle``."""
    matches = [i for i, step in enumerate(job["steps"]) if needle in str(step.get("run", ""))]
    assert len(matches) == 1, f"expected one step running {needle!r}"
    return matches[0]


def test_the_items_workflow_runs_every_step_in_order(document: dict[Any, Any]) -> None:
    """workflow · build runs name, link, describe and refresh in order; index refreshes before it embeds."""
    build_job, index_job = document["jobs"]["build"], document["jobs"]["index"]

    order = [_index(build_job, needle) for needle in ("items name", "items link", "items describe", "items refresh")]
    assert order == sorted(order)
    assert _index(index_job, "items refresh") < _index(index_job, "items embed")


def test_the_link_step_receives_the_linker_variables(build: dict[str, Any]) -> None:
    """workflow · the link step takes its four LINK_* settings from the repository variables of the same names."""
    env = _step(build, "items link")["env"]

    assert {name: env[name] for name in LINK_VARIABLES} == {name: f"${{{{ vars.{name} }}}}" for name in LINK_VARIABLES}


def test_the_link_step_writes_a_skipped_link_to_the_summary(build: dict[str, Any]) -> None:
    """workflow · a run that skips the link (no approved linker version) writes that line to the job summary."""
    run = _step(build, "items link")["run"]

    assert "skipped: no approved linker version" in run
    assert "GITHUB_STEP_SUMMARY" in run


def test_the_dispatch_inputs_reach_the_translate_drain(document: dict[Any, Any]) -> None:
    """workflow · the two dispatch inputs default to 60 batches and 600 seconds, and the translate drain receives both."""
    inputs = document[True]["workflow_dispatch"]["inputs"]
    assert (inputs["max_batches"]["default"], inputs["time_budget_seconds"]["default"]) == ("60", "600")
    translate = document["jobs"]["translate"]
    env = str(translate["env"])

    assert "inputs.max_batches" in env and "inputs.time_budget_seconds" in env
    run = _step(translate, "translate drain")["run"]
    assert "--max-batches" in run and "--time-budget-seconds" in run


def test_the_schedule_is_off_when_the_items_variable_is_unset(document: dict[Any, Any]) -> None:
    """Negative path: the schedule runs the build only when DISCOVERY_ITEMS_SCHEDULE is enabled; the later jobs follow it."""
    assert document[True]["schedule"] == [{"cron": "10 8 * * *"}]
    assert document["jobs"]["build"]["if"] == SCHEDULE_IF
    assert document["jobs"]["translate"]["if"] == "always() && needs.build.result != 'skipped'"
    assert document["jobs"]["index"]["if"] == "always() && needs.build.result != 'skipped'"


def test_an_unset_linker_variable_is_removed_before_the_link_command(build: dict[str, Any], tmp_path: Path) -> None:
    """Negative path: an empty LINK_* variable is unset before items link runs, so the code default applies."""
    run = _step(build, "items link")["run"]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python"
    fake.write_text(
        '#!/bin/bash\necho "FINDER=${LINK_FINDER_MODEL-absent}"\necho "CONFIRM=${LINK_CONFIRM_MODEL-absent}"\n'
    )
    fake.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
        "LINK_FINDER_MODEL": "",
        "LINK_CONFIRM_MODEL": "confirm-model",
        "LINK_EMBEDDING_MODEL": "",
        "LINK_CONCURRENCY": "",
    }

    result = subprocess.run(["bash", "-c", run], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    assert "FINDER=absent" in result.stdout
    assert "CONFIRM=confirm-model" in result.stdout


def test_the_items_workflow_passes_no_gate_report() -> None:
    """Negative path: no step of the items workflow reads or writes a gate report (the link gate is the approved version)."""
    assert not re.search(r"gate[- _]report", PATH.read_text(), re.IGNORECASE)
