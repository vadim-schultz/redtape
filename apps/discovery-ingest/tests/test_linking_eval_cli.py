"""``items sample-key`` and ``items eval``: exit codes, the report file and the refusals (D2, step 8)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from discovery_ingest.cli.items import items_app, key_commands
from discovery_ingest.linking.eval_run import EvalPorts
from discovery_ingest.linking.key_file import read_key, write_key
from discovery_ingest.linking.key_sample import SamplePorts, WeightedEntry
from typer.testing import CliRunner

from linking_fakes import FakeRetrieval, gate_rows, make_ports, row

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
ENTRIES = [WeightedEntry(f"entry {number}", number + 1) for number in range(6)]


def _eval_ports(monkeypatch: pytest.MonkeyPatch, ports: EvalPorts) -> None:
    """Replace the builder that would read the API and the credentials with ``ports``."""
    monkeypatch.setattr(key_commands, "build_eval_ports", lambda ctx: ports)


def test_eval_exits_0_and_writes_the_report_on_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: a key the pipeline matches exits 0, prints ``passed`` and writes the report file."""
    ports, rows = gate_rows(wrong=0)
    _eval_ports(monkeypatch, ports)
    key, report = tmp_path / "key.jsonl", tmp_path / "gate-report.json"
    write_key(key, rows)

    result = CliRunner().invoke(items_app, ["eval", "--key", str(key), "--report", str(report)])

    assert result.exit_code == EXIT_OK, result.output
    assert json.loads(result.stdout.splitlines()[-1])["passed"] is True
    assert json.loads(report.read_text(encoding="utf-8"))["passed"] is True


def test_eval_exits_1_on_fail_and_still_writes_the_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: 13 wrong links exit 1, and the report file still holds the figures and the mistakes."""
    ports, rows = gate_rows(wrong=13)
    _eval_ports(monkeypatch, ports)
    key, report = tmp_path / "key.jsonl", tmp_path / "gate-report.json"
    write_key(key, rows)

    result = CliRunner().invoke(items_app, ["eval", "--key", str(key), "--report", str(report)])

    assert result.exit_code == EXIT_FAILED, result.output
    written = json.loads(report.read_text(encoding="utf-8"))
    assert (written["passed"], written["wrong_links"], len(written["mistakes"])) == (False, 13, 13)


def test_eval_exits_2_on_an_unlabelled_key_without_a_model_or_a_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path: an unlabelled row exits 2 before any model call and writes no report."""
    ports, retrieval, finder, confirmer = make_ports({"e0": ["Alpha"]}, {"e0": (1,)}, ["Alpha"])
    _eval_ports(monkeypatch, ports)
    key, report = tmp_path / "key.jsonl", tmp_path / "gate-report.json"
    write_key(key, [row(0, "e0", None)])

    result = CliRunner().invoke(items_app, ["eval", "--key", str(key), "--report", str(report)])

    assert result.exit_code == EXIT_USAGE, result.output
    assert not report.exists()
    assert (retrieval.calls, finder.calls, confirmer.calls) == ([], [], [])


def test_eval_exits_2_on_a_key_file_that_does_not_parse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: a broken key line exits 2 with the line number, before any builder runs."""
    _eval_ports(monkeypatch, gate_rows(wrong=0)[0])
    key = tmp_path / "key.jsonl"
    key.write_text("not json\n", encoding="utf-8")

    result = CliRunner().invoke(items_app, ["eval", "--key", str(key), "--report", str(tmp_path / "r.json")])

    assert result.exit_code == EXIT_USAGE, result.output
    assert "line 1" in result.output


def test_sample_key_exits_0_and_writes_the_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: the sample writes its rows and exits 0."""
    retrieval = FakeRetrieval({entry.text: [entry.text] for entry in ENTRIES})
    monkeypatch.setattr(key_commands, "build_sample_ports", lambda ctx: SamplePorts(ENTRIES, retrieval))
    out = tmp_path / "key.jsonl"

    result = CliRunner().invoke(items_app, ["sample-key", "--out", str(out), "--size", "4", "--seed", "7"])

    assert result.exit_code == EXIT_OK, result.output
    assert len(read_key(out)) == 4


def test_sample_key_exits_2_and_keeps_an_existing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: an existing key file exits 2 and keeps its bytes."""
    retrieval = FakeRetrieval({entry.text: [entry.text] for entry in ENTRIES})
    monkeypatch.setattr(key_commands, "build_sample_ports", lambda ctx: SamplePorts(ENTRIES, retrieval))
    out = tmp_path / "key.jsonl"
    out.write_text("labelled by hand\n", encoding="utf-8")

    result = CliRunner().invoke(items_app, ["sample-key", "--out", str(out), "--size", "4"])

    assert result.exit_code == EXIT_USAGE, result.output
    assert out.read_text(encoding="utf-8") == "labelled by hand\n"
    assert retrieval.calls == []
