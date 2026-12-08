"""Raw score of a gold pair: the best-member cosine is the score, and a missing signal leaves the blend."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.evidence import PairEvidence, score_pair
from app.features.resolution.domain.settings import ResolutionSettings


def test_gold_pair_raw_score_uses_the_best_member_cosine(weights: ResolutionSettings) -> None:
    """Happy path: a gold pair with member cosine 0.9 and no other signal scores 0.9 by its member term."""
    evidence = PairEvidence(exact_alias=False, cannot_link=False, member_cosine=0.9)

    assert score_pair(evidence, weights) == pytest.approx(0.9)


def test_missing_member_cosine_scores_neutral_not_zero(weights: ResolutionSettings) -> None:
    """Negative path: a missing member cosine leaves the blend, so a title cosine of 0.8 still scores 0.8."""
    evidence = PairEvidence(exact_alias=False, cannot_link=False, title_cosine=0.8, member_cosine=None)

    assert score_pair(evidence, weights) == pytest.approx(0.8)
