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


def _leaf_threshold() -> float:
    """Return the leaf threshold the ingest calibration file ships."""
    threshold = json.loads(CALIBRATION.read_text(encoding="utf-8"))["levels"]["leaf"]["threshold"]
    assert threshold is not None
    return float(threshold)


def test_code_at_the_threshold_is_kept() -> None:
    """Happy partner · a code whose confidence equals the shipped leaf threshold stays in the list."""
    threshold = _leaf_threshold()
    assert codes_at_threshold([CalibratedCode("taxes-and-duties", confidence=threshold)], threshold) == [
        "taxes-and-duties"
    ]


def test_code_below_threshold_is_not_kept() -> None:
    """Negative · in one list, the code below the threshold is dropped and the code at or above it is kept."""
    threshold = _leaf_threshold()
    codes = [
        CalibratedCode("taxes-and-duties", confidence=0.9),
        CalibratedCode("moving-house", confidence=threshold - 0.1),
    ]
    assert codes_at_threshold(codes, threshold) == ["taxes-and-duties"]
