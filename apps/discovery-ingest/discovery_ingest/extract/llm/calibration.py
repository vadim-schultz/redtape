"""Map a raw per-code confidence to the precision measured on the labelled census (K4).

The shipped ``calibration.json`` holds two tables, one for top-level codes and one for leaf codes.
Each bin carries the precision of the votes at or above its lower bound (``precision_basis``).
"""

from __future__ import annotations

from functools import cache
from importlib import resources

from discovery_ingest.extract.llm.calibration_table import CalibrationTable, LevelTable

_CALIBRATION_FILE = "calibration.json"


class UncalibratedExtractorError(Exception):
    """An extractor version has no calibration table in the shipped calibration file."""


@cache
def shipped_calibration() -> CalibrationTable:
    """Return the shipped calibration table, parsed and checked once per process."""
    text = resources.files(__package__).joinpath(_CALIBRATION_FILE).read_text(encoding="utf-8")
    return CalibrationTable.model_validate_json(text)


def load_calibration(extractor_version: str) -> CalibrationTable:
    """Return the shipped table for ``extractor_version``; raise when it measures another version."""
    table = shipped_calibration()
    if table.extractor_version != extractor_version:
        raise UncalibratedExtractorError(f"no calibration table for extractor version {extractor_version}")
    return table


def _level_of(code: str) -> LevelTable:
    """Return the shipped table of the level that ``code`` belongs to: top-level or leaf."""
    table = shipped_calibration()
    return table.levels.top if code in table.top_level_codes else table.levels.leaf


def calibrated_precision(code: str, raw: float) -> float:
    """Return the precision measured for ``raw`` at the level of ``code``; ``raw`` is in [0, 1]."""
    bins = _level_of(code).bins
    return bins[min(int(raw * len(bins)), len(bins) - 1)].precision


def meets_threshold(code: str, raw: float) -> bool:
    """Return whether ``raw`` reaches the shipped threshold of the level of ``code``."""
    return raw >= _level_of(code).threshold
