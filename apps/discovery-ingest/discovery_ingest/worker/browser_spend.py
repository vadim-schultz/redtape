"""Run each browser call, add up its browser time, and stop the drain on a provider limit or credential refusal."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic
from typing import TypeVar

from discovery_ingest.browser.errors import BrowserAuthError, BrowserError, BrowserQuotaExceeded
from discovery_ingest.worker.stop import StopDrain

T = TypeVar("T")


@dataclass(slots=True)
class _Cost:
    """The browser time of one call: the milliseconds it reported, or ``None`` to count the wall time."""

    started: float
    ms: int | None = None

    def spent_ms(self) -> int:
        """Return the browser milliseconds to count: what the call reported, else the wall time since it started."""
        return round((monotonic() - self.started) * 1000) if self.ms is None else self.ms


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
        cost = _Cost(monotonic())
        try:
            return self._run(action, cost_ms, cost)
        finally:
            self._used_ms += cost.spent_ms()

    def _run(self, action: Callable[[], T], cost_ms: Callable[[T], int], cost: _Cost) -> T:
        try:
            result = action()
        except BrowserError as err:
            cost.ms = err.ms_used
            self._limit(err)
            raise
        cost.ms = cost_ms(result)
        return result

    def _limit(self, err: BrowserError) -> None:
        """Turn a limit or a credential refusal into the stop that ends the drain; any other error passes through."""
        if isinstance(err, BrowserQuotaExceeded):
            raise StopDrain("browser_quota", str(err)) from err
        if isinstance(err, BrowserAuthError):
            raise StopDrain("error", f"Cloudflare rejected the browser credentials: {err}") from err
