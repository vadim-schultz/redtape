"""The canary's recording wrapper: passes the calls through and notes which URLs the fused call measured."""

from __future__ import annotations

from typing import Protocol

from discovery_ingest.browser.canary_run import CanaryBrowser
from discovery_ingest.browser.errors import ScreenshotOversize
from discovery_ingest.browser.port import RenderedPage, ScreenshotImage


class MeasuringBrowser(CanaryBrowser, Protocol):
    """The canary's two calls plus the extra scripts that the measure sends after the accept step."""

    def screenshot(
        self, url: str, *, consent_click: bool = True, extra_scripts: tuple[str, ...] = ()
    ) -> ScreenshotImage:
        """Return the image and DOM of ``url``."""
        ...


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
