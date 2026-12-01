"""The three probes: ``browser probe``, ``llm probe`` and ``fim probe``. Each returns the table lines and whether it failed."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import httpx

from discovery_ingest.browser.canary_report import canary_lines
from discovery_ingest.browser.canary_run import CanaryBrowser, run_canary
from discovery_ingest.browser.client import CloudflareBrowserClient
from discovery_ingest.browser.consent import has_leftover_consent_widget
from discovery_ingest.browser.errors import BrowserError, ScreenshotOversize
from discovery_ingest.browser.port import RenderedPage, ScreenshotImage
from discovery_ingest.browser.probe import run_probe as run_browser_probe_plan
from discovery_ingest.browser.probe_plan import probe_plan
from discovery_ingest.browser.probe_report import report_lines as browser_report_lines
from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.config import BrowserSettings, load_bot_settings
from discovery_ingest.extract.decode import decode_html
from discovery_ingest.extract.llm.probe import run_probe as run_llm_probe_plan
from discovery_ingest.extract.llm.probe_report import report_lines as llm_report_lines
from discovery_ingest.fim.probe import gate_passed, probe_keys, probe_lines
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.worker.fetcher import PoliteUrlFetcher

LLM_MIN_INTERVAL_SECONDS = 1.0


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    """The table lines to print and whether the probe failed (Cloudflare refused, or the FIM gate did not pass)."""

    lines: list[str]
    failed: bool


def plain_size(url: str) -> int | None:
    """Return the byte size of a polite plain GET of ``url`` (no credentials involved), or ``None`` when it failed."""
    outcome = PoliteUrlFetcher(user_agent=load_bot_settings().user_agent).get(url)
    return outcome.byte_length if not outcome.failed else None


def browser_probe(
    settings: BrowserSettings,
    *,
    urls: Sequence[str],
    error_urls: Sequence[str],
    variants: Sequence[str] | None,
    max_browser_seconds: float,
) -> ProbeOutcome:
    """Call each quick action of the plan for every URL and report the table."""
    chosen = None if variants is None else list(variants)
    plan = probe_plan(list(urls), list(error_urls), user_agent=load_bot_settings().user_agent, variants=chosen)
    throttle = Throttle(settings.browser_min_interval_seconds)
    with httpx.Client() as http:
        report = run_browser_probe_plan(
            settings,
            plan,
            http=http,
            throttle=throttle,
            max_ms=round(max_browser_seconds * 1000),
            plain_size=plain_size,
        )
    return ProbeOutcome(browser_report_lines(report, settings), report.refused)


def canary_probe(
    settings: BrowserSettings, *, urls: Sequence[str], required: int, max_browser_seconds: float
) -> ProbeOutcome:
    """Compare /content with the fused /snapshot on ``required`` stable pages from ``urls``; fails when the canary does."""
    with httpx.Client(trust_env=True) as http:
        client = CloudflareBrowserClient(settings, user_agent=load_bot_settings().user_agent, http=http)
        return canary_outcome(client, urls, required=required, max_ms=round(max_browser_seconds * 1000))


class _FusedRecorder:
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


def canary_outcome(browser: CanaryBrowser, urls: Sequence[str], *, required: int, max_ms: int) -> ProbeOutcome:
    """Run the fused-render canary, then count leftover widgets on the production path for each measured URL."""
    recorder = _FusedRecorder(browser)
    run = run_canary(recorder, urls, required=required, max_ms=max_ms)
    results = [(url, _has_leftover_widget(browser, url)) for url in recorder.measured]
    return ProbeOutcome([*canary_lines(run), *_leftover_lines(results)], not run.verdict.passed)


def _has_leftover_widget(browser: CanaryBrowser, url: str) -> bool | None:
    """Return whether the production DOM of ``url`` (accept click on) still shows a widget; ``None`` when unmeasured."""
    html = _production_dom(browser, url)
    return None if html is None else has_leftover_consent_widget(html)


def _production_dom(browser: CanaryBrowser, url: str) -> str | None:
    """Return the DOM of the production screenshot of ``url``; ``None`` when Cloudflare sent no DOM or no image."""
    try:
        shot = browser.screenshot(url, consent_click=True)
    except ScreenshotOversize as oversize:
        return None if oversize.page is None else oversize.page.html
    except BrowserError:
        return None
    return shot.html


def _leftover_lines(results: Sequence[tuple[str, bool | None]]) -> list[str]:
    """Return one ``leftover`` line per URL, then the count of leftover pages among the measured URLs."""
    lines = [f"leftover={'unmeasured' if found is None else int(found)} url={url}" for url, found in results]
    measured = [found for _, found in results if found is not None]
    return [*lines, f"leftover consent widgets: {sum(measured)} of {len(measured)} measured pages"]


def llm_probe(settings: LlmSettings, *, models: Sequence[str], fixture: Path, max_neurons: float) -> ProbeOutcome:
    """Clean the fixture, send it to each model and report the table."""
    throttle = Throttle(LLM_MIN_INTERVAL_SECONDS)
    html = decode_html(fixture.read_bytes(), None)
    with httpx.Client(trust_env=True) as http:
        report = run_llm_probe_plan(settings, list(models), html, http=http, throttle=throttle, max_neurons=max_neurons)
    return ProbeOutcome(llm_report_lines(report, settings), report.refused)


def fim_probe(base_url: str, keys: Sequence[str]) -> ProbeOutcome:
    """Fetch each steckbrief and report its status; the probe fails when the gate does not pass."""
    fetcher = PoliteUrlFetcher(user_agent=load_bot_settings().user_agent)
    results = probe_keys(fetcher, base_url, list(keys))
    return ProbeOutcome(probe_lines(results), not gate_passed(results))
