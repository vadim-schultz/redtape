"""The visible-widget measure: the first write, the interval, the count reader, and the selector lists."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from discovery_ingest.browser import consent_measure
from discovery_ingest.browser.consent import CMP_VENDORS
from discovery_ingest.browser.consent_measure import CONSENT_MEASURE_SCRIPT, MEASURE_SELECTORS, read_visible_count
from selectolax.lexbor import LexborHTMLParser

FIXTURES = Path(__file__).parent / "fixtures" / "consent"
BUNDESAGENTUR_HIDE_SELECTORS = ("bahf-cookie-disclaimer-dpl3", "#bahf-cookie-disclaimer-modal")
BZST_HIDE_SELECTORS = ("#cookiebanner", ".c-cookiebanner")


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


def test_measure_writes_the_first_value_before_any_wait() -> None:
    """CONSENT_MEASURE_SCRIPT · the first write of the attribute comes before any await, timeout or interval."""
    first = CONSENT_MEASURE_SCRIPT.find('write("0")')

    assert first != -1, "the snippet has no initial write of 0"
    before = CONSENT_MEASURE_SCRIPT[:first]
    assert "await" not in before
    assert "setTimeout" not in before
    assert "setInterval" not in before


def test_measure_recomputes_the_count_every_100_ms_or_less() -> None:
    """CONSENT_MEASURE_SCRIPT · a setInterval recomputes the count every 100 ms or less, so the value at capture is current."""
    match = re.search(r"setInterval\(\w+, (\d+)\)", CONSENT_MEASURE_SCRIPT)

    assert match is not None, "the snippet has no setInterval"
    assert int(match.group(1)) <= 100


def test_measure_has_no_wait_constant() -> None:
    """consent_measure · MEASURE_WAIT_MS is removed, because the first write no longer waits for a fixed time."""
    assert not hasattr(consent_measure, "MEASURE_WAIT_MS")


def test_measure_error_branch_writes_error_from_a_catch_block() -> None:
    """CONSENT_MEASURE_SCRIPT · a failing count writes "error" from a catch block, so a failure is never read as zero."""
    assert re.search(r'catch \(e\) \{[^}]*"error"', CONSENT_MEASURE_SCRIPT) is not None


def test_measure_selectors_cover_every_vendor_hide_selector() -> None:
    """MEASURE_SELECTORS · every hide selector of CMP_VENDORS is in the measure list, so the two cannot drift apart."""
    vendor_hide = [selector for vendor in CMP_VENDORS for selector in vendor.hide]

    assert _uncovered(vendor_hide, MEASURE_SELECTORS) == []


def test_measure_selectors_cover_the_bundesagentur_banner() -> None:
    """MEASURE_SELECTORS · the Bundesagentur host and its dialog, the banner on arbeitsagentur.de, are in the measure list."""
    missing = [selector for selector in BUNDESAGENTUR_HIDE_SELECTORS if selector not in MEASURE_SELECTORS]

    assert missing == []


def test_measure_selectors_cover_the_bzst_banner() -> None:
    """MEASURE_SELECTORS · the bzst.de section and its class, the Matomo consent banner, are in the measure list."""
    missing = [selector for selector in BZST_HIDE_SELECTORS if selector not in MEASURE_SELECTORS]

    assert missing == []


def test_measure_selectors_leave_content_elements_alone() -> None:
    """MEASURE_SELECTORS · no measure selector matches an element of a content page, so the measure cannot count content."""
    page = LexborHTMLParser((FIXTURES / "content_page.html").read_text(encoding="utf-8"))

    matched = [selector for selector in MEASURE_SELECTORS if page.css_first(selector) is not None]
    assert matched == []
