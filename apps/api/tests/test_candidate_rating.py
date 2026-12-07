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
