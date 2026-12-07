"""Document confidence: the resolution confidence of the members, discounted from the card confidence."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MemberConfidence:
    """The assignment confidence of one member and the mentions that back it."""

    confidence: float
    mention_count: int


def resolution_confidence(members: Sequence[MemberConfidence]) -> float:
    """Return the mention-weighted mean of the member confidences. A one-member document is 1.0."""
    raise NotImplementedError


def discount_confidence(card_confidence: float, resolution: float) -> float:
    """Return the card confidence discounted by the resolution confidence."""
    raise NotImplementedError
