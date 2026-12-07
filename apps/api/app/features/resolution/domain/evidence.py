"""Evidence for one candidate and one document, and the raw score that the evidence gives."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from app.features.resolution.domain.settings import ResolutionSettings


@dataclass(frozen=True, slots=True)
class PairEvidence:
    """The signals that compare a candidate with a document. A ``None`` signal is missing, not zero."""

    exact_alias: bool
    cannot_link: bool
    title_cosine: float | None = None
    member_cosine: float | None = None
    category_agreement: float | None = None
    edge_jaccard: float | None = None
    jurisdiction_overlap: float | None = None
    url_overlap: float | None = None


class WeightedSignal(NamedTuple):
    """A present signal and the weight it carries in the blend."""

    value: float
    weight: float


def _present_signals(evidence: PairEvidence, settings: ResolutionSettings) -> tuple[WeightedSignal, ...]:
    """Return each signal that is present, with its weight. A missing signal is left out."""
    pairs = (
        (evidence.title_cosine, settings.weight_title),
        (evidence.member_cosine, settings.weight_member),
        (evidence.category_agreement, settings.weight_category),
        (evidence.edge_jaccard, settings.weight_edge),
        (evidence.jurisdiction_overlap, settings.weight_jurisdiction),
        (evidence.url_overlap, settings.weight_url),
    )
    return tuple(WeightedSignal(value, weight) for value, weight in pairs if value is not None)


def _clamp_unit(value: float) -> float:
    """Return ``value`` limited to the range [0, 1]."""
    return min(1.0, max(0.0, value))


def _blend(signals: tuple[WeightedSignal, ...]) -> float:
    """Return the weighted mean of ``signals``, or zero when no signal is present.

    Raises ``ValueError`` when signals are present but their weights sum to zero, because a blend needs weight.
    """
    if not signals:
        return 0.0
    total_weight = sum(signal.weight for signal in signals)
    if total_weight == 0:
        raise ValueError("the present signals carry zero total weight")
    return _clamp_unit(sum(signal.value * signal.weight for signal in signals) / total_weight)


def score_pair(evidence: PairEvidence, settings: ResolutionSettings) -> float:
    """Return the raw score of a candidate and document pair, in [0, 1].

    A cannot-link pair scores zero. An exact alias scores one. Otherwise the score is the weighted mean
    of the signals that are present.
    """
    if evidence.cannot_link:
        return 0.0
    if evidence.exact_alias:
        return 1.0
    return _blend(_present_signals(evidence, settings))
