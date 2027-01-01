"""``items eval``: the key is checked before any model call, the gate figures are counted and the report keeps the mistakes (D2, step 8)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from discovery_ingest.linking.eval_report import EvalReport, write_report
from discovery_ingest.linking.eval_run import run_eval
from discovery_ingest.linking.key_check import KeyRefused
from discovery_ingest.linking.key_file import KeyRow
from discovery_ingest.linking.version import linker_version

from linking_fakes import INPUTS, SHA, gate_rows, make_ports, row

EXPECTED_FIELDS = {
    "linker_version",
    "finder_model",
    "confirm_model",
    "embedding_model",
    "key_sha256",
    "entries",
    "checked_by_owner",
    "wrong_links",
    "required_links",
    "found_links",
    "invalid_replies",
    "mistakes",
    "passed",
}


def test_eval_writes_counts_and_mistakes() -> None:
    """Happy path: the figures count the links of each entry, and the mistake list names the row that missed."""
    names = {"e0": ["Alpha"], "e1": ["Alpha", "Gamma"], "e2": ["Delta"]}
    picks = {"e0": (1,), "e1": (1, 2), "e2": (1,)}
    ports, _, _, _ = make_ports(names, picks, ["Alpha", "Beta", "Gamma", "Delta"])
    rows = [
        row(0, "e0", ["Alpha"], checked=True),
        row(1, "e1", ["Beta"]),
        row(2, "e2", [], acceptable=["Delta"]),
    ]

    report = run_eval(rows, ports, key_sha256=SHA)

    assert (report.entries, report.checked_by_owner) == (3, 1)
    assert (report.wrong_links, report.required_links, report.found_links) == (2, 2, 1)
    assert report.invalid_replies == 0
    assert [mistake.n for mistake in report.mistakes] == [1]
    assert report.passed is False


def test_eval_counts_an_invalid_reply_as_not_found() -> None:
    """Negative path: an invalid reply links nothing, its required link counts as not found, and the row is a mistake."""
    ports, _, _, _ = make_ports({"e0": ["Alpha"]}, {"e0": None}, ["Alpha"])

    report = run_eval([row(0, "e0", ["Alpha"])], ports, key_sha256=SHA)

    assert (report.invalid_replies, report.required_links, report.found_links, report.wrong_links) == (1, 1, 0, 0)
    assert [mistake.n for mistake in report.mistakes] == [0]


@pytest.mark.parametrize(
    ("key_row", "problem"),
    [
        (row(0, "e0", None), "unlabelled"),
        (row(0, "e0", ["Unbekannt"]), "unknown"),
        (row(0, "e0", ["Alpha"], acceptable=["Unbekannt"]), "unknown"),
    ],
    ids=["unlabelled", "unknown-required", "unknown-acceptable"],
)
def test_eval_refuses_unlabelled_or_unknown_names_before_a_model_call(key_row: KeyRow, problem: str) -> None:
    """Negative path: a key with an unlabelled row or a name outside the registry is refused, and no model is called."""
    ports, retrieval, finder, confirmer = make_ports({"e0": ["Alpha"]}, {"e0": (1,)}, ["Alpha"])

    with pytest.raises(KeyRefused, match=problem):
        run_eval([key_row], ports, key_sha256=SHA)

    assert retrieval.calls == []
    assert finder.calls == []
    assert confirmer.calls == []


def test_eval_passes_a_key_the_pipeline_matches() -> None:
    """Happy path: 400 correct rows with 100 checked pass the gate, and the figures say so."""
    ports, rows = gate_rows(wrong=0)

    report = run_eval(rows, ports, key_sha256=SHA)

    assert report.passed is True
    assert (report.entries, report.checked_by_owner, report.wrong_links) == (400, 100, 0)
    assert (report.required_links, report.found_links, report.mistakes) == (400, 400, [])


@pytest.mark.parametrize(("wrong", "passed"), [(12, True), (13, False)], ids=["at-the-bound", "over-the-bound"])
def test_eval_fails_the_gate_just_above_three_percent_of_entries(wrong: int, passed: bool) -> None:
    """Negative path: 13 wrong links on 400 entries fail the gate; 12 pass, and the report keeps every mistake."""
    ports, rows = gate_rows(wrong=wrong)

    report = run_eval(rows, ports, key_sha256=SHA)

    assert report.passed is passed
    assert report.wrong_links == wrong
    assert len(report.mistakes) == wrong


def test_report_file_holds_the_gate_fields(tmp_path: Path) -> None:
    """Happy path: the report file holds every gate field, and it is written even when the gate fails."""
    ports, rows = gate_rows(wrong=13)
    report = run_eval(rows, ports, key_sha256=SHA)
    path = tmp_path / "nested" / "gate-report.json"

    write_report(path, report)

    written: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    assert set(written) == EXPECTED_FIELDS
    assert written["passed"] is False
    assert written["linker_version"] == linker_version(INPUTS)
    assert written["key_sha256"] == SHA
    assert EvalReport.model_validate(written) == report
