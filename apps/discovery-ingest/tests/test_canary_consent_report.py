"""The canary's leftover count: one line per measured URL, read from the production screenshot path (consent click on)."""

from __future__ import annotations

from pathlib import Path

from discovery_ingest.operations.probes import canary_outcome

from canary_fakes import FakeCanaryBrowser

URL = "https://www.arbeitsagentur.de/link/ozg3-003"
FIXTURES = Path(__file__).parent / "fixtures" / "consent"


def test_canary_report_counts_leftover_consent_widgets() -> None:
    """canary_outcome · a banner left on the production path reports one leftover for its URL, measured with the accept click on."""
    banner = (FIXTURES / "onetrust.html").read_text(encoding="utf-8")
    browser = FakeCanaryBrowser(renders={URL: [banner, banner]}, fused={URL: banner})

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"leftover=1 url={URL}" in outcome.lines
    assert "leftover consent widgets: 1 of 1 measured pages" in outcome.lines
    assert True in browser.consent_clicks


def test_canary_report_counts_zero_for_clean_pages() -> None:
    """canary_outcome · a clean page reports zero leftovers for its URL."""
    clean = (FIXTURES / "content_page.html").read_text(encoding="utf-8")
    browser = FakeCanaryBrowser(renders={URL: [clean, clean]}, fused={URL: clean})

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"leftover=0 url={URL}" in outcome.lines
    assert "leftover consent widgets: 0 of 1 measured pages" in outcome.lines
