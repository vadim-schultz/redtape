"""Fixed-interval rate limiter for the OpenPLZ client."""

from __future__ import annotations

import time


class RateLimiter:
    """Simple fixed-interval rate limiter (sync)."""

    def __init__(self, rps: float) -> None:
        """Allow at most ``rps`` calls per second; reject a non-positive rate."""
        if rps <= 0:
            raise ValueError("rps must be > 0")
        self._min_interval_s = 1.0 / rps
        self._last_ts = 0.0

    def wait(self) -> None:
        """Sleep until the minimum interval since the previous call has passed."""
        now = time.monotonic()
        elapsed = now - self._last_ts
        if elapsed < self._min_interval_s:
            time.sleep(self._min_interval_s - elapsed)
        self._last_ts = time.monotonic()
