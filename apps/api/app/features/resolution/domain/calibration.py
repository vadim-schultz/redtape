"""Calibration: maps a raw pair score to the precision measured for that score on the gold set."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CalibrationPoint:
    """One measured point: the precision observed at a raw score."""

    score: float
    precision: float


class InvalidCalibrationTable(ValueError):
    """A calibration table in which the precision falls as the score rises."""


@dataclass(frozen=True, slots=True)
class Calibration:
    """A table of measured points. A raw score maps to the precision of its nearest point."""

    points: tuple[CalibrationPoint, ...]

    def precision_for(self, score: float) -> float:
        """Return the measured precision of the point nearest to ``score``."""
        raise NotImplementedError
