"""Category gold metrics and the stratified sample builder (chapter K3)."""

from __future__ import annotations

import pytest
from discovery_ingest.extract.llm.evaluation.category_metrics import CategoryPair, UnlabelledSampleError
from discovery_ingest.extract.llm.evaluation.category_report import category_report_lines


def test_metrics_report_precision_and_recall_per_code() -> None:
    """category_report_lines · precision, recall and the none rate per code on six labelled pages with known answers; a page labelled with no code counts as labelled."""
    pairs = [
        CategoryPair("p1", ("housing",), ("housing",)),
        CategoryPair("p2", ("housing", "work"), ("work",)),
        CategoryPair("p3", (), ("housing",)),
        CategoryPair("p4", ("work",), ("housing", "work")),
        CategoryPair("p5", (), ("work",)),
        CategoryPair("p6", (), ()),
    ]

    assert category_report_lines(pairs) == [
        "| code | precision | recall | none rate |",
        "| housing | 0.50 | 0.33 | 0.33 |",
        "| work | 1.00 | 0.67 | 0.33 |",
    ]


def test_metrics_refuse_an_unlabelled_sample() -> None:
    """category_report_lines · a page with no gold label raises UnlabelledSampleError that names it, so no metric is reported (negative)."""
    pairs = [
        CategoryPair("p1", ("housing",), ("housing",)),
        CategoryPair("p2", ("work",), None),
    ]

    with pytest.raises(UnlabelledSampleError, match="p2"):
        category_report_lines(pairs)
