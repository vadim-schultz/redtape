"""IngestSettings · the PVOG request interval: its default of one second and its refusal of a negative value."""

from __future__ import annotations

import pytest
from discovery_ingest.config import load_ingest_settings
from pydantic import ValidationError


def test_the_pvog_request_interval_defaults_to_one_second(monkeypatch: pytest.MonkeyPatch) -> None:
    """IngestSettings · happy: without the variable the PVOG request interval is 1.0 seconds."""
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.delenv("PVOG_REQUEST_INTERVAL_SECONDS", raising=False)

    assert load_ingest_settings().pvog_request_interval_seconds == 1.0


def test_a_negative_pvog_request_interval_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """IngestSettings · negative: PVOG_REQUEST_INTERVAL_SECONDS=-1 raises ValidationError."""
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("PVOG_REQUEST_INTERVAL_SECONDS", "-1")

    with pytest.raises(ValidationError):
        load_ingest_settings()
