"""Calibration: a raw score maps to the measured precision, and a non-monotone table is rejected."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.calibration import Calibration, CalibrationPoint, InvalidCalibrationTable

MEASURED = (
    CalibrationPoint(score=0.2, precision=0.10),
    CalibrationPoint(score=0.5, precision=0.60),
    CalibrationPoint(score=0.9, precision=0.97),
)


def test_calibration_maps_score_to_measured_precision() -> None:
    """A raw score maps to the precision of the nearest measured point."""
    calibration = Calibration(points=MEASURED)

    assert calibration.precision_for(0.85) == pytest.approx(0.97)
    assert calibration.precision_for(0.30) == pytest.approx(0.10)
    assert calibration.precision_for(0.45) == pytest.approx(0.60)


def test_non_monotone_table_is_rejected() -> None:
    """A table whose precision falls as the score rises is rejected with a validation error."""
    falling = (CalibrationPoint(score=0.2, precision=0.8), CalibrationPoint(score=0.9, precision=0.4))

    with pytest.raises(InvalidCalibrationTable, match="falls"):
        Calibration(points=falling)


def test_empty_calibration_table_is_rejected() -> None:
    """A table with no measured points cannot map any score, so it is rejected at construction."""
    with pytest.raises(InvalidCalibrationTable, match="empty"):
        Calibration(points=())
