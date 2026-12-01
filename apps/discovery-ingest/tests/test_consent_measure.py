"""The visible-widget measure: the count reader, and a selector list that covers every vendor hide selector."""

from __future__ import annotations

from pathlib import Path

import pytest
from discovery_ingest.browser.consent import CMP_VENDORS
from discovery_ingest.browser.consent_measure import MEASURE_SELECTORS, read_visible_count
from selectolax.lexbor import LexborHTMLParser

FIXTURES = Path(__file__).parent / "fixtures" / "consent"


def _uncovered(vendor_selectors: list[str], measure_selectors: tuple[str, ...]) -> list[str]:
    return [selector for selector in vendor_selectors if selector not in measure_selectors]


def test_measure_reads_the_visible_count_from_the_html_attribute() -> None:
    """read_visible_count · data-consent-visible="2" on the html element reads as 2."""
    assert read_visible_count('<html lang="de" data-consent-visible="2"><body></body></html>') == 2


@pytest.mark.parametrize(
    "html",
    [
        '<html lang="de"><body></body></html>',
        '<html lang="de" data-consent-visible="error"><body></body></html>',
        '<html lang="de" data-consent-visible="x2"><body></body></html>',
    ],
    ids=["missing", "error", "not-an-integer"],
)
def test_measure_reports_unmeasured_when_the_attribute_is_missing_or_not_an_integer(html: str) -> None:
    """read_visible_count · a missing or non-integer value is None (unmeasured), never zero."""
    assert read_visible_count(html) is None


def test_measure_selectors_cover_every_vendor_hide_selector() -> None:
    """MEASURE_SELECTORS · every hide selector of CMP_VENDORS is in the measure list, so the two cannot drift apart."""
    vendor_hide = [selector for vendor in CMP_VENDORS for selector in vendor.hide]

    assert _uncovered(vendor_hide, MEASURE_SELECTORS) == []


def test_measure_selectors_leave_content_elements_alone() -> None:
    """MEASURE_SELECTORS · no measure selector matches an element of a content page, so the measure cannot count content."""
    page = LexborHTMLParser((FIXTURES / "content_page.html").read_text(encoding="utf-8"))

    matched = [selector for selector in MEASURE_SELECTORS if page.css_first(selector) is not None]
    assert matched == []
