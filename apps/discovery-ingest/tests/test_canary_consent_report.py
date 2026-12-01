"""The canary's consent count: visible widgets after the accept step, one line per measured URL, with the extra-call cost."""

from __future__ import annotations

from pathlib import Path

from discovery_ingest.operations.probes import canary_outcome

from canary_fakes import FakeCanaryBrowser

URL = "https://www.arbeitsagentur.de/link/ozg3-003"
FIXTURES = Path(__file__).parent / "fixtures" / "consent"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _measured(html: str, count: str) -> str:
    """Return ``html`` as the measure snippet leaves it: the count written on the html element."""
    return html.replace('<html lang="de">', f'<html lang="de" data-consent-visible="{count}">', 1)


def test_canary_report_counts_leftover_consent_widgets() -> None:
    """canary_outcome · a banner still visible after the accept step counts as one visible widget for its URL."""
    banner = _fixture("onetrust.html")
    browser = FakeCanaryBrowser(
        renders={URL: [banner, banner]}, fused={URL: banner}, measured={URL: _measured(banner, "1")}
    )

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"visible=1 presence=1 url={URL}" in outcome.lines
    assert "consent widgets visible: 1 of 1 measured pages" in outcome.lines
    assert "measure browser seconds=2.0 calls=1" in outcome.lines
    assert True in browser.consent_clicks


def test_canary_report_counts_zero_for_clean_pages() -> None:
    """canary_outcome · a clean page counts zero visible widgets for its URL."""
    clean = _fixture("content_page.html")
    browser = FakeCanaryBrowser(
        renders={URL: [clean, clean]}, fused={URL: clean}, measured={URL: _measured(clean, "0")}
    )

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"visible=0 presence=0 url={URL}" in outcome.lines
    assert "consent widgets visible: 0 of 1 measured pages" in outcome.lines


def test_canary_report_marks_the_bzst_page_unmeasured_when_the_script_is_blocked() -> None:
    """canary_outcome · bzst.de blocks inline scripts, so no count is written; the page reads unmeasured, never zero."""
    banner = _fixture("bzst_cookiebanner.html")
    browser = FakeCanaryBrowser(renders={URL: [banner, banner]}, fused={URL: banner}, measured={URL: banner})

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"visible=unmeasured presence=1 url={URL}" in outcome.lines


def test_canary_report_marks_a_missing_count_as_unmeasured() -> None:
    """canary_outcome · a measured DOM with no count is unmeasured, never zero; the presence diagnostic still reports."""
    banner = _fixture("onetrust.html")
    browser = FakeCanaryBrowser(renders={URL: [banner, banner]}, fused={URL: banner}, measured={URL: banner})

    outcome = canary_outcome(browser, [URL], required=1, max_ms=60_000)

    assert f"visible=unmeasured presence=1 url={URL}" in outcome.lines
    assert "consent widgets visible: 0 of 0 measured pages" in outcome.lines
