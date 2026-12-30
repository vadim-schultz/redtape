"""Run each browser call, add up its browser time, and stop the drain on a provider limit or credential refusal."""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic
from typing import TypeVar

from discovery_ingest.browser.errors import BrowserAuthError, BrowserError, BrowserQuotaExceeded
from discovery_ingest.worker.stop import StopDrain

T = TypeVar("T")


class BrowserSpend:
    """Count the browser time of a run; map a provider limit to :class:`StopDrain`. No amount of time is refused."""

    def __init__(self) -> None:
        """Start at no browser time."""
        self._used_ms = 0

    @property
    def used_seconds(self) -> float:
        """Browser seconds this run has spent."""
        return self._used_ms / 1000

    def call(self, action: Callable[[], T], cost_ms: Callable[[T], int]) -> T:
        """Run ``action`` and count its browser time; ``cost_ms`` reads the milliseconds from the result."""
        started, ms = monotonic(), None
        try:
            result = action()
            ms = cost_ms(result)
            return result
        except BrowserError as err:
            ms = err.ms_used
            self._limit(err)
            raise
        finally:
            self._count(started, ms)

    def _count(self, started: float, ms: int | None) -> None:
        """Add what the call reported, else the wall time since ``started``."""
        self._used_ms += round((monotonic() - started) * 1000) if ms is None else ms

    def _limit(self, err: BrowserError) -> None:
        """Turn a limit or a credential refusal into the stop that ends the drain; any other error passes through."""
        if isinstance(err, BrowserQuotaExceeded):
            raise StopDrain("browser_quota", str(err)) from err
        if isinstance(err, BrowserAuthError):
            raise StopDrain("error", f"Cloudflare rejected the browser credentials: {err}") from err
