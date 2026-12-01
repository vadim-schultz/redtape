"""The leftover cookie/consent detector on the screenshot path: each banner fixture is flagged, a content page is not."""

from __future__ import annotations

from pathlib import Path

import pytest
from discovery_ingest.browser.consent import has_leftover_consent_widget

FIXTURES = Path(__file__).parent / "fixtures" / "consent"
BANNER_FIXTURES = (
    "onetrust.html",
    "cookiebot.html",
    "usercentrics_shadow.html",
    "sourcepoint_iframe.html",
    "polish_banner.html",
    "turkish_banner.html",
    "late_banner.html",
    "arbeitsagentur_bahf.html",
    "bzst_cookiebanner.html",
)


def _html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", BANNER_FIXTURES)
def test_detector_flags_each_banner_fixture(name: str) -> None:
    """has_leftover_consent_widget · each banner fixture, one case per file, reports a leftover widget."""
    assert has_leftover_consent_widget(_html(name))


def test_detector_passes_content_page_without_banner() -> None:
    """has_leftover_consent_widget · a content page with a cookie-policy footer link is not flagged."""
    assert not has_leftover_consent_widget(_html("content_page.html"))
