"""Per-code precision, recall and none rate over labelled category pairs, as report table rows."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from discovery_ingest.extract.llm.evaluation.metrics import Counts
from discovery_ingest.extract.llm.schema import Code

HEADER = "| code | precision | recall | none rate |"
"""The first row of the category table."""
_Labelled = list[tuple[frozenset[Code], frozenset[Code]]]


@dataclass(frozen=True, slots=True)
class CategoryPair:
    """One page's predicted and gold codes; ``gold`` is ``None`` while the page is unlabelled, and ``()`` when it has no code."""

    page_id: str
    predicted: tuple[Code, ...]
    gold: tuple[Code, ...] | None


class UnlabelledSampleError(ValueError):
    """A sample holds pages without a gold label, so no metric is reported."""


def _labelled(pairs: Sequence[CategoryPair]) -> _Labelled:
    unlabelled = [pair.page_id for pair in pairs if pair.gold is None]
    if unlabelled:
        raise UnlabelledSampleError(f"unlabelled pages, so no metric is reported: {', '.join(unlabelled)}")
    return [(frozenset(pair.predicted), frozenset(pair.gold)) for pair in pairs if pair.gold is not None]


def _code_row(code: Code, labelled: _Labelled) -> str:
    counts = Counts(
        correct=sum(code in predicted and code in gold for predicted, gold in labelled),
        predicted=sum(code in predicted for predicted, _ in labelled),
        gold=sum(code in gold for _, gold in labelled),
    )
    gold_pages = [predicted for predicted, gold in labelled if code in gold]
    no_answer = sum(not predicted for predicted in gold_pages)
    none_rate = no_answer / len(gold_pages) if gold_pages else 0.0
    return f"| {code} | {counts.precision:.2f} | {counts.recall:.2f} | {none_rate:.2f} |"


def category_report_lines(pairs: Sequence[CategoryPair]) -> list[str]:
    """Return the table header and one row per code with its precision, recall and none rate."""
    labelled = _labelled(pairs)
    codes = sorted({code for predicted, gold in labelled for code in (*predicted, *gold)})
    return [HEADER, *(_code_row(code, labelled) for code in codes)]
