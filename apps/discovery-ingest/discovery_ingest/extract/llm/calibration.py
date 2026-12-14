"""Map a raw per-code confidence to the precision measured on the labelled census (K4).

The shipped ``calibration.json`` holds two tables, one for top-level codes and one for leaf codes.
Each bin carries the precision of the votes at or above its lower bound (``precision_basis``).
"""

from __future__ import annotations

from functools import cache
from importlib import resources
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_CALIBRATION_FILE = "calibration.json"


class UncalibratedExtractorError(Exception):
    """An extractor version has no calibration table in the shipped calibration file."""


class MeasuredBin(BaseModel):
    """One confidence bin and the precision measured at or above its lower bound."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    lower: float = Field(ge=0, le=1)
    upper: float = Field(ge=0, le=1)
    predicted: int = Field(ge=1)
    correct: int = Field(ge=0)
    precision: float = Field(ge=0, le=1)


class LevelTable(BaseModel):
    """The bins of one level and the lowest raw confidence that reaches the target precision."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float | None = Field(ge=0, le=1)
    bins: tuple[MeasuredBin, ...] = Field(min_length=1)


class CalibrationLevels(BaseModel):
    """The top-level and leaf tables of the calibration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    top: LevelTable
    leaf: LevelTable


class CalibrationTable(BaseModel):
    """The shipped calibration: the extractor version it measures and its two level tables."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    extractor_version: str
    census: str
    census_pages: int
    census_pages_judged: int
    census_labels: str
    target_precision: float = Field(ge=0, le=1)
    precision_basis: Literal["at_or_above"]
    top_level_codes: frozenset[str]
    levels: CalibrationLevels


@cache
def shipped_calibration() -> CalibrationTable:
    """Return the shipped calibration table, parsed once per process."""
    text = resources.files(__package__).joinpath(_CALIBRATION_FILE).read_text(encoding="utf-8")
    return CalibrationTable.model_validate_json(text)


def load_calibration(extractor_version: str) -> CalibrationTable:
    """Return the shipped table for ``extractor_version``; raise when it measures another version."""
    table = shipped_calibration()
    if table.extractor_version != extractor_version:
        raise UncalibratedExtractorError(f"no calibration table for extractor version {extractor_version}")
    return table


def calibrated_precision(code: str, raw: float) -> float:
    """Return the precision measured for ``raw`` at the level of ``code``; ``raw`` is in [0, 1]."""
    table = shipped_calibration()
    level = table.levels.top if code in table.top_level_codes else table.levels.leaf
    index = min(int(raw * len(level.bins)), len(level.bins) - 1)
    return level.bins[index].precision


def meets_target(code: str, raw: float) -> bool:
    """Return whether the calibrated precision of ``code`` at ``raw`` reaches the shipped target precision."""
    return calibrated_precision(code, raw) >= shipped_calibration().target_precision
