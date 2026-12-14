"""The shape of the shipped calibration table, and the checks that keep its threshold consistent with its bins (K4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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


def _check_level(level: LevelTable, target: float) -> None:
    """Raise when precision falls as confidence rises, or the threshold is not the first bin at the target."""
    precisions = [measured.precision for measured in level.bins]
    if any(later < earlier for earlier, later in zip(precisions, precisions[1:], strict=False)):
        raise ValueError("precision falls as the confidence rises")
    reached = [measured.lower for measured in level.bins if measured.precision >= target]
    if level.threshold != (reached[0] if reached else None):
        raise ValueError("threshold is not the lowest bin that reaches the target")


def choose_threshold(pass_through: Mapping[float, float], target: float) -> float:
    """Return the candidate threshold whose pass-through is closest to ``target``; a tie goes to the higher one."""
    raise NotImplementedError(f"threshold choice for target {target} is not written yet")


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

    @model_validator(mode="after")
    def _levels_agree_with_target(self) -> CalibrationTable:
        """Check both levels against the target precision."""
        for level in (self.levels.top, self.levels.leaf):
            _check_level(level, self.target_precision)
        return self
