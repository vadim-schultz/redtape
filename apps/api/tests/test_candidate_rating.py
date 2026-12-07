"""``features/candidates/domain/rating``: the one rating a card shows, from the steps, the category score and the similarity."""

from __future__ import annotations

import pytest
from app.features.candidates.domain.rating import RatingInputs, RatingWeights, rating_of
from pydantic import ValidationError


def test_steps_and_category_score_blend_by_the_confidence_weight() -> None:
    """rating · steps and category score blend by the confidence weight."""
    weights = RatingWeights(confidence=0.5, similarity=0.3)
    all_steps = RatingInputs(has_category=True, has_edges=True, has_snapshot=True, has_screenshot=True, confidence=0.6)
    two_steps = RatingInputs(
        has_category=True, has_edges=True, has_snapshot=False, has_screenshot=False, confidence=0.5
    )

    assert rating_of(all_steps, weights) == pytest.approx(0.8)
    assert rating_of(two_steps, weights) == pytest.approx(0.5)


def test_a_weight_outside_zero_to_one_is_rejected() -> None:
    """rating · a weight outside 0..1 is rejected."""
    with pytest.raises(ValidationError):
        RatingWeights(confidence=1.5, similarity=0.3)


def test_a_similarity_blends_in_by_the_similarity_weight() -> None:
    """rating · a similarity blends in by the similarity weight."""
    weights = RatingWeights(confidence=0.5, similarity=0.3)
    matched = RatingInputs(
        has_category=True, has_edges=True, has_snapshot=True, has_screenshot=True, confidence=0.6, similarity=0.9
    )

    assert rating_of(matched, weights) == pytest.approx(0.83)


def test_no_similarity_is_not_zero_similarity() -> None:
    """rating · no similarity is not zero similarity."""
    weights = RatingWeights(confidence=0.5, similarity=0.3)
    no_match = RatingInputs(has_category=True, has_edges=True, has_snapshot=True, has_screenshot=True, confidence=0.6)
    zero_match = RatingInputs(
        has_category=True, has_edges=True, has_snapshot=True, has_screenshot=True, confidence=0.6, similarity=0.0
    )

    assert rating_of(no_match, weights) == pytest.approx(0.8)
    assert rating_of(zero_match, weights) == pytest.approx(0.56)
