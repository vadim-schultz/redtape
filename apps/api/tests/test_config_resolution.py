"""Document-resolution thresholds: placeholder defaults, the floor below accept rule, and the margin bounds."""

from __future__ import annotations

from pathlib import Path

import app
import pytest
from app.config import Settings
from pydantic import BaseModel, ConfigDict, ValidationError

CALIBRATION_FILE = Path(app.__file__).resolve().parent / "features" / "resolution" / "data" / "calibration_v1.json"


class _CalibratedAccept(BaseModel):
    """The accept that calibration_v1.json records. The other fields are provenance."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    accept: float


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def test_resolution_thresholds_load_an_ordered_pair_by_default() -> None:
    """Happy path: the placeholder floor sits below accept, and the defaults load without an override."""
    defaults = _settings()

    assert 0 <= defaults.resolution_floor < defaults.resolution_accept <= 1
    assert 0 <= defaults.resolution_hysteresis_margin <= 1


@pytest.mark.parametrize(
    ("floor", "accept"), [(0.9, 0.8), (0.8, 0.8)], ids=["floor-above-accept", "floor-equals-accept"]
)
def test_resolution_floor_not_below_accept_is_rejected(floor: float, accept: float) -> None:
    """Negative path: a floor that is not below accept fails validation at load, so no resolver can start on it."""
    with pytest.raises(ValidationError, match="resolution_floor must be below resolution_accept"):
        _settings(resolution_floor=floor, resolution_accept=accept)


def test_resolution_floor_below_accept_is_accepted() -> None:
    """Happy partner: a floor below accept loads, and the two values are kept as given."""
    tuned = _settings(resolution_floor=0.4, resolution_accept=0.7, resolution_group_threshold=0.6)

    assert (tuned.resolution_floor, tuned.resolution_accept) == (0.4, 0.7)


@pytest.mark.parametrize("margin", [-0.01, 1.5], ids=["below-zero", "above-one"])
def test_resolution_hysteresis_margin_outside_the_unit_interval_is_rejected(margin: float) -> None:
    """Negative path: a hysteresis margin outside [0, 1] fails validation, because it is a confidence gap."""
    with pytest.raises(ValidationError):
        _settings(resolution_hysteresis_margin=margin)


@pytest.mark.parametrize("margin", [0.0, 0.1, 1.0], ids=["zero", "typical", "one"])
def test_resolution_hysteresis_margin_inside_the_unit_interval_is_accepted(margin: float) -> None:
    """Happy partner: a margin in [0, 1], including both ends, loads as given."""
    assert _settings(resolution_hysteresis_margin=margin).resolution_hysteresis_margin == margin


def test_accept_default_is_the_calibrated_accept() -> None:
    """Happy path: the resolution_accept default equals the accept that calibration_v1.json records."""
    calibrated = _CalibratedAccept.model_validate_json(CALIBRATION_FILE.read_text(encoding="utf-8"))

    assert _settings().resolution_accept == calibrated.accept


def test_accept_below_the_floor_is_rejected() -> None:
    """Negative path: an accept below the floor fails validation, so a calibrated value cannot invert the band."""
    with pytest.raises(ValidationError, match="resolution_floor must be below resolution_accept"):
        _settings(resolution_floor=0.5, resolution_accept=0.4)


def test_group_threshold_defaults_to_eighty_hundredths() -> None:
    """Happy path: the group threshold defaults to 0.80, which sits below the calibrated accept."""
    defaults = _settings()

    assert defaults.resolution_group_threshold == 0.80
    assert defaults.resolution_group_threshold < defaults.resolution_accept


@pytest.mark.parametrize(("group", "accept"), [(0.7, 0.7), (0.8, 0.7)], ids=["equals-accept", "above-accept"])
def test_group_threshold_at_or_above_the_accept_is_rejected(group: float, accept: float) -> None:
    """Negative path: a group threshold at or above accept fails validation at load, because a group is looser than a merge."""
    with pytest.raises(ValidationError, match="resolution_group_threshold must be below resolution_accept"):
        _settings(resolution_group_threshold=group, resolution_accept=accept)


@pytest.mark.parametrize("threshold", [-0.01, 0.0, 1.0], ids=["below-zero", "zero", "one"])
def test_group_threshold_outside_the_open_unit_interval_is_rejected(threshold: float) -> None:
    """Negative path: a group threshold at or outside the ends of [0, 1] fails validation, so no pass runs on a degenerate cut."""
    with pytest.raises(ValidationError, match="resolution_group_threshold"):
        _settings(resolution_group_threshold=threshold)


@pytest.mark.parametrize("threshold", [0.01, 0.80, 0.99], ids=["near-zero", "default", "near-one"])
def test_group_threshold_inside_the_open_unit_interval_is_accepted(threshold: float) -> None:
    """Happy partner: a threshold inside (0, 1) and below the default accept loads as given."""
    assert _settings(resolution_group_threshold=threshold).resolution_group_threshold == threshold
