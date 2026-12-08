"""The resolution drain: run batches until the policy or a stop ends it, then write the spend and report."""

from __future__ import annotations

from collections.abc import Callable

from discovery_ingest.resolution.api import ResolutionAPI
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.drain_loop import Finish, drain_until_stop, monotonic
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.report import build_report, remaining_of
from discovery_ingest.worker.resolve_batch import ResolveContext, run_resolve_batch
from discovery_ingest.worker.tally import Tally


def run_resolve_drain(ctx: ResolveContext, policy: DrainPolicy, clock: Callable[[], float] = monotonic) -> DrainReport:
    """Run batches until ``policy`` or a stop signal ends the drain; ``clock`` measures the time budget."""
    tally = Tally()
    finish = drain_until_stop(lambda: run_resolve_batch(ctx, tally), policy, clock)
    ctx.adjudicator.settle_tally(tally)
    return build_report(tally, finish, _remaining(ctx.api))


def report_without_claim(api: ResolutionAPI, finish: Finish) -> DrainReport:
    """Report a drain that stopped before its first claim, with the queue as it stands."""
    return build_report(Tally(), finish, _remaining(api))


def _remaining(api: ResolutionAPI) -> int | None:
    return remaining_of(lambda: api.summary().ready)
