"""The canary's browser side: record the URLs that the fused call measured, and read each one's visible consent widgets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from discovery_ingest.browser.canary_run import CanaryBrowser
from discovery_ingest.browser.consent import has_leftover_consent_widget
from discovery_ingest.browser.consent_measure import CONSENT_MEASURE_SCRIPT, read_visible_count
from discovery_ingest.browser.errors import BrowserError, ScreenshotOversize
from discovery_ingest.browser.port import RenderedPage, ScreenshotImage


class MeasuringBrowser(CanaryBrowser, Protocol):
    """The canary's two calls plus the extra scripts that the measure sends after the accept step."""

    def screenshot(
        self, url: str, *, consent_click: bool = True, extra_scripts: tuple[str, ...] = ()
    ) -> ScreenshotImage:
        """Return the image and DOM of ``url``."""
        ...


@dataclass(frozen=True, slots=True)
class PageMeasure:
    """One canary URL's extra call: the visible count (``None`` when unmeasured), the presence flag and the browser cost."""

    url: str
    visible: int | None
    presence: bool | None
    browser_ms: int


class FusedRecorder:
    """Pass the canary's browser calls through and note each URL whose fused call returned a page."""

    def __init__(self, browser: CanaryBrowser) -> None:
        """Keep the wrapped browser and start with no measured URLs."""
        self._browser = browser
        self.measured: list[str] = []

    def render(self, url: str) -> RenderedPage:
        """Return the /content render of ``url``."""
        return self._browser.render(url)

    def screenshot(self, url: str, *, consent_click: bool = True) -> ScreenshotImage:
        """Return the fused image of ``url``; an oversize image counts when its DOM came back with it."""
        try:
            shot = self._browser.screenshot(url, consent_click=consent_click)
        except ScreenshotOversize as oversize:
            if oversize.page is not None:
                self.measured.append(url)
            raise
        self.measured.append(url)
        return shot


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
