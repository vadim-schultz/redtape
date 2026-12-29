"""Claim discovery tasks, fetch targets, and report outcomes."""

from __future__ import annotations

import sys

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.batch import DrainContext, run_batch
from discovery_ingest.worker.browser_spend import BrowserSpend
from discovery_ingest.worker.capture_enqueue import sweep_screenshots
from discovery_ingest.worker.drain_deps import DrainDeps
from discovery_ingest.worker.drain_loop import Finish, drain_until_stop
from discovery_ingest.worker.handler_table import handler_table
from discovery_ingest.worker.llm_drain import LlmDrain, open_llm_drain
from discovery_ingest.worker.llm_enqueue import LlmEnqueuer
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.report import build_report, remaining_of
from discovery_ingest.worker.snapshot_hooks import chain
from discovery_ingest.worker.tally import Tally


def _require_browser(policy: DrainPolicy, deps: DrainDeps) -> None:
    if policy.drains_browser_kinds and deps.browser is None:
        raise ValueError("a browser client is required to drain a browser kind")


def run_worker_drain(deps: DrainDeps, policy: DrainPolicy) -> DrainReport:
    """Claim and settle batches until ``policy`` says to stop.

    A browser kind needs ``deps.browser``. ``deps.after_snapshot`` is an optional hook that runs for each rendered page.

    Draining ``llm_extract`` needs ``deps.llm``. ``deps.after_extract`` runs for each page that staged mentions (no-op by
    default). ``deps.llm_enqueue`` runs after the snapshot hook of every render and queues ``llm_extract``; its failures
    are counted in the report.
    """
    _require_browser(policy, deps)
    client, spend, tally = deps.client, BrowserSpend(), Tally()
    _sweep_screenshots(deps, policy)
    llm_drain = open_llm_drain(policy, deps.llm, deps.after_extract)
    hook = chain(deps.after_snapshot, deps.llm_enqueue)
    ctx = DrainContext(client, deps.fetcher, policy, handler_table(deps, (deps.browser, spend, hook), llm_drain))
    finish = drain_until_stop(lambda: run_batch(ctx, tally), policy, deps.clock)
    _close_tally(tally, spend, (llm_drain, deps.llm_enqueue))
    return _report(client, policy, tally, finish)


def _sweep_screenshots(deps: DrainDeps, policy: DrainPolicy) -> None:
    """Queue capture_screenshot for rendered pages that lack one, before the drain claims them (chapter 8)."""
    if "capture_screenshot" not in policy.kinds or deps.screenshot_sweep_limit is None:
        return
    queued = sweep_screenshots(deps.client, limit=deps.screenshot_sweep_limit, may_capture=deps.fetcher.robots_allows)
    print(f"screenshot sweep queued={queued}", file=sys.stderr)


def _close_tally(tally: Tally, spend: BrowserSpend, llm: tuple[LlmDrain | None, LlmEnqueuer | None]) -> None:
    tally.browser_seconds_used = spend.used_seconds
    for part in llm:
        if part is not None:
            part.record(tally)


def _report(client: DiscoveryIngestClient, policy: DrainPolicy, tally: Tally, finish: Finish) -> DrainReport:
    return build_report(tally, finish, remaining_of(lambda: client.tasks.summary(kinds=policy.kinds).pending_ready))
