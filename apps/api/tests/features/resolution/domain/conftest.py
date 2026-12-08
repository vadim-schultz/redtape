"""Fixtures for the pure resolution domain."""

from __future__ import annotations

import pytest
from app.config import Settings
from app.features.resolution.domain.settings import ResolutionSettings


@pytest.fixture
def weights() -> ResolutionSettings:
    """Return the resolution weights at their declared defaults, without reading the environment."""
    return ResolutionSettings.from_settings(Settings.model_construct())
