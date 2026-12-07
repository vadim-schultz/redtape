"""Pair scoring: an exact alias scores one, a cannot-link pair scores zero, a missing signal is neutral."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.evidence import PairEvidence, score_pair
from app.features.resolution.domain.settings import ResolutionSettings


def test_exact_alias_scores_one(weights: ResolutionSettings) -> None:
    """An exact alias hit scores one, whatever the other signals say."""
    evidence = PairEvidence(exact_alias=True, cannot_link=False, title_cosine=0.4)

    assert score_pair(evidence, weights) == pytest.approx(1.0)


def test_cannot_link_pair_scores_zero_whatever_the_cosine(weights: ResolutionSettings) -> None:
    """A cannot-link pair scores zero, even with perfect cosines."""
    evidence = PairEvidence(exact_alias=False, cannot_link=True, title_cosine=1.0, member_cosine=1.0)

    assert score_pair(evidence, weights) == 0.0


def test_missing_signal_is_neutral_not_zero(weights: ResolutionSettings) -> None:
    """A missing signal leaves the blend, so a lone 0.8 title cosine scores 0.8. A present zero still pulls down."""
    lone = PairEvidence(exact_alias=False, cannot_link=False, title_cosine=0.8)
    with_zero_edge = PairEvidence(exact_alias=False, cannot_link=False, title_cosine=0.8, edge_jaccard=0.0)

    assert score_pair(lone, weights) == pytest.approx(0.8)
    assert score_pair(with_zero_edge, weights) < score_pair(lone, weights)


def test_blend_with_zero_total_weight_is_rejected() -> None:
    """Present signals whose weights sum to zero cannot be blended, so the call raises ValueError."""
    unweighted = ResolutionSettings(
        weight_title=0.0,
        weight_member=0.0,
        weight_category=0.0,
        weight_edge=0.0,
        weight_jurisdiction=0.0,
        weight_url=0.0,
    )
    evidence = PairEvidence(exact_alias=False, cannot_link=False, title_cosine=0.8)

    with pytest.raises(ValueError, match="zero total weight"):
        score_pair(evidence, unweighted)
