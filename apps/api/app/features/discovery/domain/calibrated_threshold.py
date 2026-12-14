"""Keep the category codes whose calibrated precision reaches the target precision (K4)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple


class CalibratedCode(NamedTuple):
    """A category code with the precision that its confidence was calibrated to."""

    code: str
    precision: float


def codes_at_threshold(codes: Sequence[CalibratedCode], threshold: float) -> list[str]:
    """Return the codes whose precision is at or above ``threshold``, in their original order."""
    return [item.code for item in codes if item.precision >= threshold]
