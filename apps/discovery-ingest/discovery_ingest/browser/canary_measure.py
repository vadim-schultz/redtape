"""The canary's visible-widget read: one extra call per measured URL, with the visible count, presence and cost."""

from __future__ import annotations

from dataclasses import dataclass

from discovery_ingest.browser.canary_recorder import MeasuringBrowser
from discovery_ingest.browser.consent import has_leftover_consent_widget
from discovery_ingest.browser.consent_measure import CONSENT_MEASURE_SCRIPT, read_visible_count
from discovery_ingest.browser.errors import BrowserError, ScreenshotOversize


@dataclass(frozen=True, slots=True)
class PageMeasure:
    """One canary URL's extra call: the visible count (``None`` when unmeasured), the presence flag and the browser cost."""

    url: str
    visible: int | None
    presence: bool | None
    browser_ms: int


def measure_page(browser: MeasuringBrowser, url: str) -> PageMeasure:
    """Take the extra call for ``url``: the accept step, then the measure. A failed call is unmeasured, not zero."""
    try:
        shot = browser.screenshot(url, consent_click=True, extra_scripts=(CONSENT_MEASURE_SCRIPT,))
    except ScreenshotOversize as oversize:
        return _page_from_dom(url, None if oversize.page is None else oversize.page.html, oversize.ms_used)
    except BrowserError as err:
        return PageMeasure(url, None, None, err.ms_used or 0)
    return _page_from_dom(url, shot.html, shot.ms_used)


def _page_from_dom(url: str, html: str | None, browser_ms: int) -> PageMeasure:
    """Read the visible count and the presence flag from the measured DOM; no DOM leaves both unmeasured."""
    if html is None:
        return PageMeasure(url, None, None, browser_ms)
    return PageMeasure(url, read_visible_count(html), has_leftover_consent_widget(html), browser_ms)
