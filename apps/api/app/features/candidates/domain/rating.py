"""The rating of a candidate, re-exported from the shared card rating that candidates and documents both use."""

from __future__ import annotations

from app.shared.card.rating import RatingInputs, RatingWeights, rating_of

__all__ = ["RatingInputs", "RatingWeights", "rating_of"]
