"""Document confidence: the mention-weighted mean, and a discount that never raises the card confidence."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.confidence import MemberConfidence, discount_confidence, resolution_confidence


def test_document_confidence_is_mention_weighted_mean() -> None:
    """The resolution confidence of two members is the mean of their confidences, weighted by mention count."""
    members = [MemberConfidence(confidence=0.8, mention_count=1), MemberConfidence(confidence=0.4, mention_count=3)]

    assert resolution_confidence(members) == pytest.approx(0.5)


def test_document_confidence_without_members_is_rejected() -> None:
    """A document with no members has no resolution confidence, so the call raises ValueError and returns nothing."""
    with pytest.raises(ValueError, match="no members"):
        resolution_confidence([])


@pytest.mark.parametrize("resolution", [0.0, 0.25, 0.5, 1.0])
def test_discount_never_exceeds_category_confidence(resolution: float) -> None:
    """The discount is the card confidence times the resolution, so it never exceeds the card confidence."""
    card = 0.7

    assert discount_confidence(card, resolution) == pytest.approx(card * resolution)
    assert discount_confidence(card, resolution) <= card


def test_singleton_discount_is_identity() -> None:
    """A one-member document has resolution confidence one, so the discount leaves the card confidence unchanged."""
    single = [MemberConfidence(confidence=0.3, mention_count=5)]
    resolution = resolution_confidence(single)

    assert resolution == pytest.approx(1.0)
    assert discount_confidence(0.7, resolution) == pytest.approx(0.7)
