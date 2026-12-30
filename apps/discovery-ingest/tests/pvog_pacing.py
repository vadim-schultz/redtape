"""Pacing for the PVOG client tests: no pause between requests, and no wait for a retry."""

from __future__ import annotations

from discovery_ingest.pvog.transport import Pacing

NO_PAUSE = Pacing(interval_seconds=0.0, sleep=lambda _seconds: None)
"""A pacing that never waits, so a test of the client reaches the network mock at once."""
