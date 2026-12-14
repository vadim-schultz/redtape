"""The shape of the shipped calibration table, and the rule that picks each level's threshold (K4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TARGET_PASS_THROUGH = 0.8
"""The share of judged census pages that should keep at least one code at each level (owner decision, 2026-12-14)."""


class MeasuredBin(BaseModel):
    """One confidence bin: its precision at or above the lower bound, and the pages that pass there."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    lower: float = Field(ge=0, le=1)
    upper: float = Field(ge=0, le=1)
    predicted: int = Field(ge=1)
    correct: int = Field(ge=0)
    precision: float = Field(ge=0, le=1)
    pages_passed: int = Field(ge=0)
    pass_through: float = Field(ge=0, le=1)


class LevelTable(BaseModel):
    """The bins of one level and the raw confidence at which codes of that level are kept."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float = Field(ge=0, le=1)
    bins: tuple[MeasuredBin, ...] = Field(min_length=1)


def choose_threshold(pass_through: Mapping[float, float], target: float) -> float:
    """Return the candidate whose pass-through is closest to ``target``; on a tie, the higher candidate."""
    return min(pass_through, key=lambda candidate: (round(abs(pass_through[candidate] - target), 9), -candidate))


def _check_level(level: LevelTable, target: float) -> None:
    """Raise when precision falls as confidence rises, or the threshold is not the chosen candidate."""
    precisions = [measured.precision for measured in level.bins]
    if any(later < earlier for earlier, later in zip(precisions, precisions[1:], strict=False)):
        raise ValueError("precision falls as the confidence rises")
    chosen = choose_threshold({measured.lower: measured.pass_through for measured in level.bins}, target)
    if level.threshold != chosen:
        raise ValueError("threshold is not the candidate whose pass-through is closest to the target")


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
    target_pass_through: float = Field(ge=0, le=1)
    precision_basis: Literal["at_or_above"]
    top_level_codes: frozenset[str]
    levels: CalibrationLevels

    @model_validator(mode="after")
    def _levels_match_the_chooser(self) -> CalibrationTable:
        """Check both levels: precision never falls, and each threshold is the chosen candidate."""
        for level in (self.levels.top, self.levels.leaf):
            _check_level(level, self.target_pass_through)
        return self
