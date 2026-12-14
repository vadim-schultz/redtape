"""Build the shipped calibration table from the committed census votes and the labelled census (K4).

Recalibrate after a label review with no model call. Give the three inputs explicitly:
the votes file in the app's ``calibration`` folder, the labelled census in the plan folder, and the
category contract from the API taxonomy. The table is written beside this module.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple, TypedDict

from discovery_ingest.extract.llm.calibration_table import (
    TARGET_PASS_THROUGH,
    CalibrationLevels,
    CalibrationTable,
    LevelTable,
    MeasuredBin,
    choose_threshold,
)

BINS = 10
PROCEDURE_KINDS = frozenset({"service", "form"})
OUT_PATH = Path(__file__).resolve().parent / "calibration.json"


class VoteRow(TypedDict):
    """One code a page was given, with the raw confidence."""

    code: str
    confidence: float


class PageRow(TypedDict):
    """One census page's answer: its kind, whether the call succeeded, and its votes."""

    artifact_id: str
    page_kind: str
    outcome: str
    votes: list[VoteRow]


class VotesDoc(TypedDict):
    """The committed census votes: the prompt version, the model and each page's votes."""

    prompt_version: str
    model: str
    pages: list[PageRow]


class LabelRow(TypedDict):
    """One labelled page of the census."""

    artifact_id: str
    category_codes: list[str]


class LabelsDoc(TypedDict):
    """The labelled census: the page count and one row per labelled page."""

    pages_labelled: int
    rows: list[LabelRow]


class ContractEntry(TypedDict):
    """One category of the contract, with its parent (``None`` for a top-level code)."""

    code: str
    parent_code: str | None


class ContractDoc(TypedDict):
    """The category contract."""

    categories: list[ContractEntry]


Scored = list[tuple[list[tuple[str, float]], set[str]]]


class Inputs(NamedTuple):
    """The three separate inputs, read once: votes, labels and the category contract."""

    votes: VotesDoc
    labels_doc: LabelsDoc
    labels: dict[str, list[str]]
    parents: dict[str, str | None]
    tops: frozenset[str]
    judged: list[PageRow]


def load_inputs(votes_path: Path, labels_path: Path, contract_path: Path) -> Inputs:
    """Read the votes, the labels and the contract; keep the judged procedure pages."""
    votes: VotesDoc = json.loads(votes_path.read_text(encoding="utf-8"))
    labels_doc: LabelsDoc = json.loads(labels_path.read_text(encoding="utf-8"))
    contract: ContractDoc = json.loads(contract_path.read_text(encoding="utf-8"))
    parents = {entry["code"]: entry["parent_code"] for entry in contract["categories"]}
    judged = [page for page in votes["pages"] if page["outcome"] == "ok" and page["page_kind"] in PROCEDURE_KINDS]
    return Inputs(
        votes=votes,
        labels_doc=labels_doc,
        labels={row["artifact_id"]: row["category_codes"] for row in labels_doc["rows"]},
        parents=parents,
        tops=frozenset(code for code, parent in parents.items() if not parent),
        judged=judged,
    )


def _root(parents: Mapping[str, str | None], code: str) -> str:
    """Return the top-level code of ``code`` by following ``parent_code`` to the root."""
    while parents.get(code):
        code = str(parents[code])
    return code


def _items(labels: Sequence[str], inputs: Inputs, level: str) -> set[str]:
    """Return the codes a page is labelled with at ``level``: leaf labels, or the top-level code of each label."""
    if level == "top":
        return {_root(inputs.parents, label) for label in labels}
    return {label for label in labels if label not in inputs.tops}


def _scored(inputs: Inputs, level: str) -> Scored:
    """Pair each judged page's votes at ``level`` with the codes its label expects at that level."""
    scored: Scored = []
    for page in inputs.judged:
        votes = [(vote["code"], vote["confidence"]) for vote in page["votes"]]
        at_level = [(code, raw) for code, raw in votes if (code in inputs.tops) == (level == "top")]
        scored.append((at_level, _items(inputs.labels[page["artifact_id"]], inputs, level)))
    return scored


def _bins(scored: Scored, judged_count: int) -> list[MeasuredBin]:
    """Return the at-or-above table: precision and pass-through for each bin's lower bound."""
    rows: list[MeasuredBin] = []
    for index in range(BINS):
        lower = index / BINS
        hits = [code in items for votes, items in scored for code, raw in votes if raw >= lower]
        passed = sum(1 for votes, _ in scored if any(raw >= lower for _, raw in votes))
        if not hits:
            raise ValueError(f"no votes at or above {lower}")
        rows.append(
            MeasuredBin(
                lower=lower,
                upper=(index + 1) / BINS,
                predicted=len(hits),
                correct=sum(hits),
                precision=round(sum(hits) / len(hits), 4),
                pages_passed=passed,
                pass_through=passed / judged_count,
            )
        )
    return rows


def _report(scored: Scored, threshold: float, judged_count: int) -> dict[str, float | int | None]:
    """Return the votes-based precision, the label-based recall and the pass-through at ``threshold``."""
    kept = correct = matched = expected = passed = 0
    for votes, items in scored:
        chosen = [code for code, raw in votes if raw >= threshold]
        kept += len(chosen)
        correct += sum(1 for code in chosen if code in items)
        matched += len(set(chosen) & items)
        expected += len(items)
        passed += bool(chosen)
    return {
        "threshold": threshold,
        "kept_votes": kept,
        "vote_precision": round(correct / kept, 4) if kept else None,
        "label_recall": round(matched / expected, 4) if expected else None,
        "pages_passed": passed,
        "pass_through": round(passed / judged_count, 4),
    }


def _level(inputs: Inputs, level: str) -> LevelTable:
    """Return one level's bins and the threshold the pass-through rule chooses for it."""
    bins = _bins(_scored(inputs, level), len(inputs.judged))
    threshold = choose_threshold({measured.lower: measured.pass_through for measured in bins}, TARGET_PASS_THROUGH)
    return LevelTable(threshold=threshold, bins=tuple(bins))


def table_from(inputs: Inputs, census_name: str) -> CalibrationTable:
    """Return the calibration table; the model checks that each threshold is the chosen candidate."""
    return CalibrationTable(
        extractor_version=inputs.votes["prompt_version"],
        census=census_name,
        census_pages=inputs.labels_doc["pages_labelled"],
        census_pages_judged=len(inputs.judged),
        census_labels="unverified (O-3)",
        target_pass_through=TARGET_PASS_THROUGH,
        precision_basis="at_or_above",
        top_level_codes=inputs.tops,
        levels=CalibrationLevels(top=_level(inputs, "top"), leaf=_level(inputs, "leaf")),
    )


def as_json(table: CalibrationTable) -> dict[str, object]:
    """Return the table as the JSON document that ``calibration.json`` holds, with sorted top-level codes."""
    document: dict[str, object] = table.model_dump(mode="json")
    document["top_level_codes"] = sorted(table.top_level_codes)
    return document


def build_calibration(votes_path: Path, labels_path: Path, contract_path: Path) -> dict[str, object]:
    """Return the calibration document built from the votes, the labels and the category contract."""
    return as_json(table_from(load_inputs(votes_path, labels_path, contract_path), labels_path.name))


def main(argv: Sequence[str] | None = None) -> int:
    """Rewrite the calibration file and print each level's report at its chosen threshold."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--votes", type=Path, required=True, help="committed census votes")
    parser.add_argument("--labels", type=Path, required=True, help="labelled census (plan folder)")
    parser.add_argument("--contract", type=Path, required=True, help="category contract (API taxonomy)")
    parser.add_argument("--out", type=Path, default=OUT_PATH, help="calibration file to write")
    args = parser.parse_args(argv)
    inputs = load_inputs(args.votes, args.labels, args.contract)
    table = table_from(inputs, args.labels.name)
    args.out.write_text(json.dumps(as_json(table), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for level in ("leaf", "top"):
        report = _report(_scored(inputs, level), getattr(table.levels, level).threshold, len(inputs.judged))
        print(level, json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
