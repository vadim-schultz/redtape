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
    tuned = _settings(resolution_floor=0.4, resolution_accept=0.7)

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
