"""Calibration of the extractor's per-code confidence against the labelled census (K4).

Loop 1 red phase: the functions below are stubs, so the tests that use them fail for the missing behaviour.
"""

from __future__ import annotations


class UncalibratedExtractorError(Exception):
    """An extractor version has no calibration table in the shipped calibration file."""


def load_calibration(extractor_version: str) -> object:
    """Return the calibration table of ``extractor_version``; raise when the shipped file has none."""
    raise NotImplementedError(f"calibration lookup for {extractor_version} is not written yet")


def calibrated_precision(code: str, raw: float) -> float:
    """Return the measured precision of the bin that holds ``raw`` for ``code``."""
    raise NotImplementedError(f"calibrated precision of {code} at {raw} is not written yet")
