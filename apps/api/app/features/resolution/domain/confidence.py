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
    """Return the mention-weighted mean of the member confidences. A one-member document is 1.0.

    Raises ``ValueError`` when ``members`` is empty, because a document with no members has no confidence.
    """
    if not members:
        raise ValueError("a document with no members has no resolution confidence")
    if len(members) == 1:
        return 1.0
    total_mentions = sum(member.mention_count for member in members)
    return sum(member.confidence * member.mention_count for member in members) / total_mentions


def discount_confidence(card_confidence: float, resolution: float) -> float:
    """Return the card confidence times the resolution confidence, which never exceeds the card confidence."""
    return card_confidence * resolution
