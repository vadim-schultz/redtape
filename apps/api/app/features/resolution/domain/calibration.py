"""Calibration: maps a raw pair score to the precision measured for that score on the gold set."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise


@dataclass(frozen=True, slots=True)
class CalibrationPoint:
    """One measured point: the precision observed at a raw score."""

    score: float
    precision: float


class InvalidCalibrationTable(ValueError):
    """A calibration table in which the precision falls as the score rises."""


def _fall_message(lower: CalibrationPoint, higher: CalibrationPoint) -> str:
    """Return the error text for a fall in precision between two adjacent points."""
    return (
        f"precision falls from {lower.precision} at score {lower.score} to {higher.precision} at score {higher.score}"
    )


def _check_not_empty(points: tuple[CalibrationPoint, ...]) -> None:
    """Raise when the table holds no measured point."""
    if not points:
        raise InvalidCalibrationTable("the calibration table is empty")


def _check_monotone(points: tuple[CalibrationPoint, ...]) -> None:
    """Raise when the precision falls as the score rises."""
    ordered = sorted(points, key=lambda point: point.score)
    for lower, higher in pairwise(ordered):
        if higher.precision < lower.precision:
            raise InvalidCalibrationTable(_fall_message(lower, higher))


@dataclass(frozen=True, slots=True)
class Calibration:
    """A table of measured points. A raw score maps to the precision of its nearest point."""

    points: tuple[CalibrationPoint, ...]

    def __post_init__(self) -> None:
        """Reject a table that is empty or whose precision falls as the score rises."""
        _check_not_empty(self.points)
        _check_monotone(self.points)

    def precision_for(self, score: float) -> float:
        """Return the measured precision of the point nearest to ``score``."""
        nearest = min(self.points, key=lambda point: abs(point.score - score))
        return nearest.precision
