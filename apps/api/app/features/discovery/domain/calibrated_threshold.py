"""Keep the category codes whose raw confidence reaches the calibrated threshold (K4)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple


class CalibratedCode(NamedTuple):
    """A category code with the raw confidence the extractor gave it."""

    code: str
    confidence: float


def codes_at_threshold(codes: Sequence[CalibratedCode], threshold: float) -> list[str]:
    """Return the codes whose confidence is at or above ``threshold``, in their original order."""
    return [item.code for item in codes if item.confidence >= threshold]
