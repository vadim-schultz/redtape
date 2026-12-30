"""The real process: ``python -m discovery_ingest`` exit codes and streams, independent of ``main()``."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]


def _run(*args: str, cwd: Path = APP) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("DISCOVERY_")}
    env["COLUMNS"] = "100"
    return subprocess.run(
        [sys.executable, "-m", "discovery_ingest", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_help_exits_0_with_usage_on_stdout() -> None:
    result = _run("--help")
    assert result.returncode == 0
    assert "usage:" in result.stdout.lower()
    assert result.stderr == ""


def test_a_bad_value_exits_2_with_error_on_stderr_and_nothing_on_stdout() -> None:
    result = _run("worker", "drain", "--max-tasks", "x")
    assert result.returncode == 2
    assert "error" in result.stderr.lower()
    assert result.stdout == ""


def test_fim_probe_with_a_bad_key_exits_2() -> None:
    result = _run("fim", "probe", "--keys", "1")
    assert result.returncode == 2
    assert result.stdout == ""


def test_a_command_without_api_settings_fails_with_nothing_on_stdout(tmp_path: Path) -> None:
    # Run outside apps/discovery-ingest so a developer's local .env cannot supply DISCOVERY_API_URL.
    result = _run("translate", "summary", cwd=tmp_path)
    assert result.returncode != 0
    assert "DISCOVERY_API_URL" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("argv", [[], ["worker"]], ids=["root", "group"])
def test_no_command_prints_help_to_stdout_and_exits_2(argv: list[str]) -> None:
    result = _run(*argv)
    assert result.returncode == 2
    assert "usage:" in result.stdout.lower()
