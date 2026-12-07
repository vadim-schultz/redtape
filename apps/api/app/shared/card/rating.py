"""The rating of a card: the completed steps, the category score and, in a hybrid search, the similarity."""

from __future__ import annotations

from typing import Final, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.config import Settings, settings

_RATING_DECIMALS: Final = 4


class RatingWeights(BaseModel):
    """The weights of the rating: ``confidence`` blends the category score in, ``similarity`` the match in."""

    model_config = ConfigDict(frozen=True)

    confidence: float = Field(ge=0, le=1)
    similarity: float = Field(ge=0, le=1)

    @classmethod
    def from_settings(cls, source: Settings = settings) -> RatingWeights:
        """Return the weights that ``source`` holds; the process settings unless a test passes its own."""
        return cls(confidence=source.rating_confidence_weight, similarity=source.rating_similarity_weight)


class RatingInputs(BaseModel):
    """What a rating reads from one card: four completeness flags, the category score and the similarity."""

    has_category: bool
    has_edges: bool
    has_snapshot: bool
    has_screenshot: bool
    confidence: float
    similarity: float | None = None


class CompletenessFlags(Protocol):
    """The four completeness flags of a card; a candidate's flags satisfy it."""

    has_category: bool
    has_edges: bool
    has_snapshot: bool
    has_screenshot: bool


def rating_inputs(flags: CompletenessFlags, confidence: float, similarity: float | None = None) -> RatingInputs:
    """Return the rating inputs of a card with ``flags``, its category ``confidence`` and its ``similarity``."""
    return RatingInputs(
        has_category=flags.has_category,
        has_edges=flags.has_edges,
        has_snapshot=flags.has_snapshot,
        has_screenshot=flags.has_screenshot,
        confidence=confidence,
        similarity=similarity,
    )


def _completed_share(inputs: RatingInputs) -> float:
    """Return the share of the four completeness steps that are done."""
    flags = (inputs.has_category, inputs.has_edges, inputs.has_snapshot, inputs.has_screenshot)
    return sum(flags) / len(flags)


def _evidence(inputs: RatingInputs, weights: RatingWeights) -> float:
    """Return the completed-step share and the category score, blended by the confidence weight."""
    confidence_weight = weights.confidence
    return (1 - confidence_weight) * _completed_share(inputs) + confidence_weight * inputs.confidence


def _as_rating(value: float) -> float:
    """Return ``value`` clamped to 0..1 and rounded to four decimals, as a card shows it."""
    return round(min(1.0, max(0.0, value)), _RATING_DECIMALS)


def rating_of(inputs: RatingInputs, weights: RatingWeights) -> float:
    """Return the rating of ``inputs``: the completed-step share and the category score, blended by ``weights``."""
    evidence = _evidence(inputs, weights)
    if inputs.similarity is None:
        return _as_rating(evidence)
    similarity_weight = weights.similarity
    return _as_rating((1 - similarity_weight) * evidence + similarity_weight * inputs.similarity)
