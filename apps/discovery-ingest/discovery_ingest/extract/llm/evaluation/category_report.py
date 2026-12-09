"""The category table: one row per code with its precision, recall and none rate."""

from __future__ import annotations

from collections.abc import Sequence

from discovery_ingest.extract.llm.evaluation.category_metrics import CategoryPair, CodeScores, code_scores

HEADER = "| code | precision | recall | none rate |"
"""The first row of the category table."""


def _row(score: CodeScores) -> str:
    return f"| {score.code} | {score.counts.precision:.2f} | {score.counts.recall:.2f} | {score.none_rate:.2f} |"


def category_report_lines(pairs: Sequence[CategoryPair]) -> list[str]:
    """Return the table header and one row per code with its precision, recall and none rate."""
    return [HEADER, *(_row(score) for score in code_scores(pairs))]
