"""The rating of a candidate: the completed steps, the category score and, in a hybrid search, the similarity."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RatingWeights(BaseModel):
    """The weights of the rating: ``confidence`` blends the category score in, ``similarity`` the match in."""

    model_config = ConfigDict(frozen=True)

    confidence: float = Field(ge=0, le=1)
    similarity: float = Field(ge=0, le=1)


class RatingInputs(BaseModel):
    """What a rating reads from one candidate: four completeness flags, the category score and the similarity."""

    has_category: bool
    has_edges: bool
    has_snapshot: bool
    has_screenshot: bool
    confidence: float
    similarity: float | None = None


def _as_rating(value: float) -> float:
    """Return ``value`` clamped to 0..1 and rounded to four decimals, as a card shows it."""
    return round(min(1.0, max(0.0, value)), 4)


def rating_of(inputs: RatingInputs, weights: RatingWeights) -> float:
    """Return the rating of ``inputs``: the completed-step share and the category score, blended by ``weights``."""
    flags = (inputs.has_category, inputs.has_edges, inputs.has_snapshot, inputs.has_screenshot)
    completed = sum(flags) / len(flags)
    confidence_weight = weights.confidence
    evidence = (1 - confidence_weight) * completed + confidence_weight * inputs.confidence
    if inputs.similarity is None:
        return _as_rating(evidence)
    similarity_weight = weights.similarity
    return _as_rating((1 - similarity_weight) * evidence + similarity_weight * inputs.similarity)
