"""A browser call is counted once, at the browser time it cost, including when it failed (chapter 2 of the pipeline suite)."""

from __future__ import annotations

import httpx
import pytest
from discovery_ingest.browser.client import CloudflareBrowserClient
from discovery_ingest.browser.errors import BrowserQuotaExceeded, BrowserRequestError
from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.config import load_browser_settings
from discovery_ingest.worker.browser_spend import BrowserSpend
from discovery_ingest.worker.stop import StopDrain

ACCOUNT_ID = "acc0123456789abcdef0123456789abc"
TOKEN = "tok-SECRET-0123456789"
PAGE = "https://portal.example/service/1"


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_BROWSER_API_TOKEN", TOKEN)


def test_a_failed_browser_call_is_counted_once_at_its_reported_duration() -> None:
    """spend · a 5xx that cost 4 s counts 4 s."""
    spend = BrowserSpend()

    def fail() -> str:
        raise BrowserRequestError("Cloudflare HTTP 503", retryable=True, ms_used=4000)

    with pytest.raises(BrowserRequestError):
        spend.call(fail, len)

    assert spend.used_seconds == 4.0


def test_a_call_that_never_reached_cloudflare_counts_zero() -> None:
    """spend · a connection refused before the send counts no browser time."""
    spend = BrowserSpend()
    client = _refusing_client()

    with pytest.raises(BrowserRequestError):
        spend.call(lambda: client.render(PAGE), lambda page: page.ms_used)

    assert spend.used_seconds == 0.0


def _refusing_client() -> CloudflareBrowserClient:
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route to host", request=request)

    return CloudflareBrowserClient(
        load_browser_settings(),
        user_agent="RedtapeBot/1.0",
        http=httpx.Client(transport=httpx.MockTransport(refused)),
        throttle=Throttle(0.0),
    )


def test_a_call_that_raised_without_a_reported_cost_counts_its_wall_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """spend · an error with no ms_used (a non-Cloudflare failure) counts the measured wall time."""
    spend = BrowserSpend()
    ticks = iter([10.0, 14.5])
    monkeypatch.setattr("discovery_ingest.worker.browser_spend.monotonic", lambda: next(ticks))

    def fail() -> str:
        raise BrowserRequestError("timed out inside the adapter", retryable=True)

    with pytest.raises(BrowserRequestError):
        spend.call(fail, len)

    assert spend.used_seconds == pytest.approx(4.5)


def test_successful_calls_add_up_past_the_old_run_budget() -> None:
    """spend · two calls of 300 s count 600 s; no amount is refused."""
    spend = BrowserSpend()

    assert [spend.call(lambda: 300_000, lambda ms: ms) for _ in range(2)] == [300_000, 300_000]
    assert spend.used_seconds == 600.0


def test_a_quota_refusal_stops_the_drain_and_counts_the_call() -> None:
    """spend · negative: a 429 becomes a browser_quota stop, and the time it cost is still counted."""
    spend = BrowserSpend()

    def fail() -> str:
        raise BrowserQuotaExceeded("limit", 3600.0, ms_used=1000)

    with pytest.raises(StopDrain) as stop:
        spend.call(fail, len)

    assert (stop.value.reason, spend.used_seconds) == ("browser_quota", 1.0)
