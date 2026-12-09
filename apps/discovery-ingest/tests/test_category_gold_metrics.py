"""Category gold metrics and the stratified sample builder (chapter K3)."""

from __future__ import annotations

from collections import Counter

import pytest
from discovery_ingest.extract.llm.evaluation.category_metrics import CategoryPair, UnlabelledSampleError
from discovery_ingest.extract.llm.evaluation.category_report import category_report_lines
from discovery_ingest.extract.llm.evaluation.sample_builder import NO_CODE, SamplePage, draw_sample, stratum_key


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


def test_sample_builder_draws_each_stratum_up_to_its_size() -> None:
    """draw_sample · each stratum gives up to per_stratum captured pages, and the same seed gives the same sample (happy, partner added at conversion)."""
    pages = [
        SamplePage("f1", "form", ("housing",), "c1"),
        SamplePage("f2", "form", ("housing",), "c2"),
        SamplePage("f3", "form", ("housing",), "c3"),
        SamplePage("f4", "form", ("housing",), "c4"),
        SamplePage("s1", "service", ("work",), "c5"),
        SamplePage("s2", "service", ("work",), "c6"),
        SamplePage("s3", "service", (), "c7"),
    ]

    sample = draw_sample(pages, per_stratum=3, seed=7)

    assert dict(Counter(stratum_key(page) for page in sample)) == {
        ("form", "housing"): 3,
        ("service", "work"): 2,
        ("service", NO_CODE): 1,
    }
    assert draw_sample(pages, per_stratum=3, seed=7) == sample


def test_sample_builder_never_draws_an_uncaptured_page() -> None:
    """draw_sample · a page without a capture is never drawn, even when its stratum has room for it (negative)."""
    pages = [
        SamplePage("f1", "form", ("housing",), "c1"),
        SamplePage("f2", "form", ("housing",), None),
        SamplePage("f3", "form", ("housing",), None),
    ]

    sample = draw_sample(pages, per_stratum=5, seed=1)

    assert [page.page_id for page in sample] == ["f1"]
