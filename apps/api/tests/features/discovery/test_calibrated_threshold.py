"""Calibrated threshold: a code is kept at or above the target precision read from the calibration file (K4)."""

from __future__ import annotations

import json
from pathlib import Path

from app.features.discovery.domain.calibrated_threshold import CalibratedCode, codes_at_threshold

CALIBRATION = (
    Path(__file__).resolve().parents[4]
    / "discovery-ingest"
    / "discovery_ingest"
    / "extract"
    / "llm"
    / "calibration.json"
)


def _target_precision() -> float:
    """Return the target precision the ingest calibration file ships."""
    return float(json.loads(CALIBRATION.read_text(encoding="utf-8"))["target_precision"])


def test_code_at_the_threshold_is_kept() -> None:
    """Happy partner · a code whose calibrated precision equals the shipped target stays in the list."""
    target = _target_precision()
    assert codes_at_threshold([CalibratedCode("taxes-and-duties", target)], target) == ["taxes-and-duties"]


def test_code_below_threshold_is_not_kept() -> None:
    """Negative · in one list, the code below the target is dropped and the code at or above it is kept."""
    target = _target_precision()
    codes = [
        CalibratedCode("taxes-and-duties", 0.92),
        CalibratedCode("moving-house", target - 0.01),
    ]
    assert codes_at_threshold(codes, target) == ["taxes-and-duties"]
