"""The shipped calibration_v1.json: it loads through the D2 Calibration parser, and a falling table is rejected."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import app
import pytest
from app.features.resolution.domain.calibration import Calibration, CalibrationPoint, InvalidCalibrationTable
from pydantic import BaseModel, ConfigDict

CALIBRATION_FILE = Path(app.__file__).resolve().parent / "features" / "resolution" / "data" / "calibration_v1.json"


class _Point(BaseModel):
    """One point of the file's table, as the file spells it."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    score: float
    precision: float


class _CalibrationFile(BaseModel):
    """The parts of calibration_v1.json that the D2 parser reads. The other fields are provenance."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    version: Literal["calibration_v1"]
    points: tuple[_Point, ...]

    def to_calibration(self) -> Calibration:
        """Build the D2 calibration from the file's points, so the D2 checks run on the file's own table."""
        return Calibration(
            points=tuple(CalibrationPoint(score=point.score, precision=point.precision) for point in self.points)
        )


def _load_calibration_file() -> _CalibrationFile:
    """Read and validate the shipped calibration file."""
    return _CalibrationFile.model_validate_json(CALIBRATION_FILE.read_text(encoding="utf-8"))


def test_calibration_v1_loads_through_the_d2_parser() -> None:
    """Happy path: the shipped table loads through the D2 Calibration parser, and its version is calibration_v1."""
    shipped = _load_calibration_file()

    calibration = shipped.to_calibration()

    assert shipped.version == "calibration_v1"
    assert calibration.points
    assert all(0.0 <= point.score <= 1.0 and 0.0 <= point.precision <= 1.0 for point in calibration.points)


def test_calibration_v1_rejects_a_non_monotone_table() -> None:
    """Negative path: a file whose precision falls as the score rises is rejected by the D2 parser."""
    shipped = _load_calibration_file()
    reversed_precisions = [point.precision for point in reversed(shipped.points)]
    falling_points = tuple(
        _Point(score=point.score, precision=precision)
        for point, precision in zip(shipped.points, reversed_precisions, strict=True)
    )
    falling = shipped.model_copy(update={"points": falling_points})

    with pytest.raises(InvalidCalibrationTable, match="falls"):
        falling.to_calibration()
