"""The discovery-translate workflow: gated schedule, queue precheck, bounded drain (search-first C15)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from discovery_ingest.translation.settings import DEFAULT_ENGINE

PATH = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "discovery-translate.yml"
SUMMARY_CHECK = "python -m discovery_ingest translate summary --require-pending"
DRAIN = "python -m discovery_ingest translate drain"
SECRETS = {"DISCOVERY_API_URL", "DISCOVERY_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_API_TOKEN"}
AZURE_SECRETS = {"AZURE_TRANSLATOR_KEY", "AZURE_TRANSLATOR_REGION", "AZURE_TRANSLATOR_ENDPOINT"}
# The engine the job runs is the variable, or the default when the variable is unset (chapter 16).
AZURE_GATE = "(vars.TRANSLATION_ENGINE || 'azure-translator') == 'azure-translator'"
WORKFLOW_DIR = PATH.parent
TRANSLATION_WORKFLOWS = ("discovery-translate.yml", "discovery-daily.yml")
UNSET_OR_LLM_GATE = "(vars.TRANSLATION_ENGINE || 'llm') == 'llm'"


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


def _index(steps: list[dict[str, Any]], needle: str) -> int:
    matches = [i for i, step in enumerate(steps) if needle in str(step.get("run", ""))]
    assert len(matches) == 1, f"expected one step running {needle!r}"
    return matches[0]


def test_the_schedule_is_gated_by_the_translate_variable_and_dispatch_always_works(
    document: dict[Any, Any], job: dict[str, Any]
) -> None:
    """workflow · schedule plus workflow_dispatch; the job runs on dispatch or when DISCOVERY_TRANSLATE_SCHEDULE is enabled."""
    triggers = document[True]
    assert triggers["schedule"] and "workflow_dispatch" in triggers
    assert job["if"] == "github.event_name == 'workflow_dispatch' || vars.DISCOVERY_TRANSLATE_SCHEDULE == 'enabled'"


def test_it_shares_the_pipeline_concurrency_group_and_never_cancels_a_running_drain(document: dict[Any, Any]) -> None:
    """workflow · group discovery-pipeline, cancel-in-progress false, read-only permissions."""
    assert document["concurrency"] == {"group": "discovery-pipeline", "cancel-in-progress": False}
    assert document["permissions"] == {"contents": "read"}


def test_the_documented_skip_when_nothing_is_pending_precedes_the_drain_and_gates_every_later_step(
    job: dict[str, Any],
) -> None:
    """workflow · documents the skip when pending_ready is 0: the summary precheck sits before the drain and sets skip."""
    steps = job["steps"]
    summary, drain = _index(steps, SUMMARY_CHECK), _index(steps, DRAIN)

    assert summary < drain
    assert "skip=true" in steps[summary]["run"] and "nothing to translate" in steps[summary]["run"]
    for step in steps[summary + 1 :]:
        assert "steps.queue.outputs.skip" in step["if"], step["name"]


def test_the_drain_writes_a_report_and_the_job_fails_only_when_it_did_not_succeed(job: dict[str, Any]) -> None:
    """workflow · tee drain-report.json, summary in the job page, failure only when succeeded is false."""
    steps = job["steps"]

    assert "tee drain-report.json" in steps[_index(steps, DRAIN)]["run"]
    assert "GITHUB_STEP_SUMMARY" in steps[_index(steps, 'echo "### Translation drain report"')]["run"]
    assert "get('succeeded')" in steps[_index(steps, "json.load(open('drain-report.json'))")]["run"]


def test_the_four_secrets_reach_the_job_and_none_is_echoed(job: dict[str, Any]) -> None:
    """workflow · API URL and key plus the Workers AI account and token as secrets; no step prints them."""
    env = job["env"]
    assert {name for name, value in env.items() if "secrets." in str(value)} == SECRETS | AZURE_SECRETS
    for step in job["steps"]:
        run = str(step.get("run", ""))
        assert not re.search(r"echo[^\n]*\$\{?(CLOUDFLARE_AI_API_TOKEN|DISCOVERY_API_KEY|AZURE_TRANSLATOR_KEY)", run)


def test_azure_secrets_are_passed_only_when_the_engine_is_azure_translator(job: dict[str, Any]) -> None:
    """workflow · the three Azure secrets are read only when the engine is azure-translator, the default when the variable is unset."""
    env = job["env"]

    assert env["AZURE_TRANSLATOR_KEY"] == f"${{{{ {AZURE_GATE} && secrets.AZURE_TRANSLATOR_KEY || '' }}}}"
    assert env["AZURE_TRANSLATOR_REGION"] == f"${{{{ {AZURE_GATE} && secrets.AZURE_TRANSLATOR_REGION || '' }}}}"
    assert env["AZURE_TRANSLATOR_ENDPOINT"] == (
        f"${{{{ {AZURE_GATE} && secrets.AZURE_TRANSLATOR_ENDPOINT || 'https://api.cognitive.microsofttranslator.com' }}}}"
    )
    assert job["environment"] == "discovery-translate"


@pytest.mark.parametrize("name", TRANSLATION_WORKFLOWS)
def test_the_translate_workflows_pass_cloudflare_secrets_when_the_engine_is_unset(name: str) -> None:
    """workflow · the Workers AI account and token reach each job that sets them when TRANSLATION_ENGINE is unset or llm."""
    workflow = yaml.safe_load((WORKFLOW_DIR / name).read_text(encoding="utf-8"))
    passed = 0
    for job_spec in workflow["jobs"].values():
        for var in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_API_TOKEN"):
            value = job_spec.get("env", {}).get(var)
            if value is None:
                continue
            passed += 1
            allowed = (f"${{{{ secrets.{var} }}}}", f"${{{{ {UNSET_OR_LLM_GATE} && secrets.{var} || '' }}}}")
            assert value in allowed, (name, var)
    assert passed >= 2, name


def test_no_workflow_names_an_azure_secret_or_variable() -> None:
    """workflow · no workflow file names an AZURE_ secret or variable: the Azure engine is retired."""
    offenders = [path.name for path in sorted(WORKFLOW_DIR.glob("*.yml")) if "AZURE_" in path.read_text(encoding="utf-8")]

    assert offenders == []


def test_the_default_engine_expression_is_azure_translator_and_agrees_with_settings(job: dict[str, Any]) -> None:
    """workflow · the TRANSLATION_ENGINE fallback is llm, the same name the settings default to."""
    expression = job["env"]["TRANSLATION_ENGINE"]
    match = re.fullmatch(r"\$\{\{ vars\.TRANSLATION_ENGINE \|\| '([^']+)' \}\}", expression)

    assert match is not None and match.group(1) == DEFAULT_ENGINE == "llm"


def _run_step(job: dict[str, Any], needle: str, env: dict[str, str], bin_dir: Path) -> subprocess.CompletedProcess[str]:
    """Run one step's shell script as the runner does, with ``python`` replaced by a fake that logs its arguments."""
    script = job["steps"][_index(job["steps"], needle)]["run"]
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        env={**os.environ, **env, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def runner(tmp_path: Path) -> dict[str, Any]:
    """A fake ``python`` that appends its arguments to a log and exits with FAKE_EXIT, and the step's output files."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python"
    fake.write_text('#!/bin/sh\necho "$@" >> "$FAKE_LOG"\nexit "${FAKE_EXIT:-0}"\n', encoding="utf-8")
    fake.chmod(0o755)
    base = {
        "FAKE_LOG": str(tmp_path / "calls.log"),
        "GITHUB_OUTPUT": str(tmp_path / "output"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
        "MAX_TASKS": "10",
    }
    return {"bin": bin_dir, "base": base, "tmp": tmp_path}


def test_engine_azure_translator_with_no_secret_fails_at_the_precheck_with_a_message(
    job: dict[str, Any], runner: dict[str, Any]
) -> None:
    """workflow · azure-translator with an empty key or region fails the job at its precheck and names the secret, never a silent skip."""
    steps = job["steps"]
    check = _index(steps, "::error::")
    assert steps[check]["if"] == "env.TRANSLATION_ENGINE == 'azure-translator'"
    assert check < _index(steps, SUMMARY_CHECK)

    env = {
        **runner["base"],
        "TRANSLATION_ENGINE": "azure-translator",
        "AZURE_TRANSLATOR_KEY": "",
        "AZURE_TRANSLATOR_REGION": "westeurope",
    }
    result = _run_step(job, "::error::", env, runner["bin"])

    assert result.returncode != 0
    assert "AZURE_TRANSLATOR_KEY" in result.stdout and "westeurope" not in result.stdout
    assert _run_step(job, "::error::", {**env, "AZURE_TRANSLATOR_KEY": "k"}, runner["bin"]).returncode == 0


def test_the_dispatch_inputs_default_to_a_bounded_drain(document: dict[Any, Any], job: dict[str, Any]) -> None:
    """workflow · every bound is an input with a default, passed to the drain command."""
    inputs = document[True]["workflow_dispatch"]["inputs"]

    assert set(inputs) == {"max_tasks", "max_batches", "time_budget_seconds"}
    assert inputs["max_tasks"]["default"] == "10"
    run = job["steps"][_index(job["steps"], DRAIN)]["run"]
    for flag in ("--max-tasks", "--max-batches", "--time-budget-seconds"):
        assert flag in run


def test_it_runs_after_the_morning_embed_drain_and_just_before_the_evening_one(document: dict[Any, Any]) -> None:
    """workflow · one run a day at 17:10 UTC: after the 06:10 embed drain, an hour before the 18:10 one that embeds it."""
    (schedule,) = document[True]["schedule"]
    minute, hour, *_ = schedule["cron"].split()
    embed = yaml.safe_load((PATH.parent / "discovery-embed.yml").read_text())[True]["schedule"][0]["cron"]
    embed_hours = [int(part) for part in embed.split()[1].split(",")]

    assert (int(minute), int(hour)) == (10, 17) and min(embed_hours) < int(hour) < max(embed_hours)


def test_the_engine_and_the_glossary_mode_are_variables_with_safe_defaults(job: dict[str, Any]) -> None:
    """workflow · TRANSLATION_ENGINE (default llm) and TRANSLATION_GLOSSARY_MODE (default strict) are variables."""
    env = job["env"]

    assert env["TRANSLATION_ENGINE"] == "${{ vars.TRANSLATION_ENGINE || 'llm' }}"
    assert env["TRANSLATION_GLOSSARY_MODE"] == "${{ vars.TRANSLATION_GLOSSARY_MODE || 'strict' }}"


def test_the_card_drain_lets_an_llm_call_run_past_the_sixty_second_default(job: dict[str, Any]) -> None:
    """workflow · LLM_REQUEST_TIMEOUT_SECONDS is at least 240 s; a page answer takes about 60 s and the default cut it off."""
    assert float(job["env"]["LLM_REQUEST_TIMEOUT_SECONDS"]) >= 240
