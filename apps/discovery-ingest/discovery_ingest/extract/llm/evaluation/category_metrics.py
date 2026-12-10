"""Category gold metrics: the labelled page pairs, the errors they raise and the scores per code."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from discovery_ingest.extract.llm.evaluation.metrics import Counts
from discovery_ingest.extract.llm.schema import Code

_Labelled = list[tuple[frozenset[Code], frozenset[Code]]]


@dataclass(frozen=True, slots=True)
class CategoryPair:
    """One page's predicted and gold codes; ``gold`` is ``None`` while the page is unlabelled, and ``()`` when it has no code."""

    page_id: str
    predicted: tuple[Code, ...]
    gold: tuple[Code, ...] | None


class UnlabelledSampleError(ValueError):
    """A sample holds pages without a gold label, so no metric is reported."""


@dataclass(frozen=True, slots=True)
class CodeScores:
    """How one code scored: its page counts and the share of its gold pages the model answered with no code."""

    code: Code
    counts: Counts
    none_rate: float


def _refuse_unlabelled(pairs: Sequence[CategoryPair]) -> None:
    unlabelled = [pair.page_id for pair in pairs if pair.gold is None]
    if unlabelled:
        raise UnlabelledSampleError(f"unlabelled pages, so no metric is reported: {', '.join(unlabelled)}")


def _labelled(pairs: Sequence[CategoryPair]) -> _Labelled:
    _refuse_unlabelled(pairs)
    return [(frozenset(pair.predicted), frozenset(pair.gold)) for pair in pairs if pair.gold is not None]


def _counts(code: Code, labelled: _Labelled) -> Counts:
    return Counts(
        correct=sum(code in predicted and code in gold for predicted, gold in labelled),
        predicted=sum(code in predicted for predicted, _ in labelled),
        gold=sum(code in gold for _, gold in labelled),
    )


def _none_rate(code: Code, labelled: _Labelled) -> float:
    gold_pages = [predicted for predicted, gold in labelled if code in gold]
    no_answer = sum(not predicted for predicted in gold_pages)
    return no_answer / len(gold_pages) if gold_pages else 0.0


def _code_scores(code: Code, labelled: _Labelled) -> CodeScores:
    return CodeScores(code, _counts(code, labelled), _none_rate(code, labelled))


def code_scores(pairs: Sequence[CategoryPair]) -> tuple[CodeScores, ...]:
    """Return one :class:`CodeScores` per code that a page predicts or labels, in code order."""
    labelled = _labelled(pairs)
    codes = sorted({code for predicted, gold in labelled for code in (*predicted, *gold)})
    return tuple(_code_scores(code, labelled) for code in codes)
