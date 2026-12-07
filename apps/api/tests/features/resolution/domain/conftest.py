"""Fixtures for the pure resolution domain."""

from __future__ import annotations

import pytest
from app.config import Settings
from app.features.resolution.domain.settings import ResolutionSettings


@pytest.fixture
def weights() -> ResolutionSettings:
    """Return the resolution weights built from the configured defaults."""
    return ResolutionSettings.from_settings(Settings(_env_file=None))
