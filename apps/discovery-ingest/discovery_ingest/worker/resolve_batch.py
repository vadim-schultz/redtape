"""Claim one batch of resolution packets, decide each one and post its verdict; a stop signal ends the batch."""

from __future__ import annotations

from dataclasses import dataclass

from discovery_ingest.resolution.adjudicate import Adjudicator
from discovery_ingest.resolution.api import ResolutionAPI
from discovery_ingest.resolution.models import ClaimedPacket, CompleteItem, ItemResult
from discovery_ingest.resolution.verdict import verdict_payload
from discovery_ingest.worker.batch import BatchResult
from discovery_ingest.worker.lease_settle import refusals_as_stops
from discovery_ingest.worker.stop import StopDrain
from discovery_ingest.worker.tally import COMPLETED, FAILED, Tally


@dataclass(frozen=True, slots=True)
class ResolveContext:
    """Everything one resolution drain shares across batches."""

    api: ResolutionAPI
    adjudicator: Adjudicator
    max_tasks: int


def run_resolve_batch(ctx: ResolveContext, tally: Tally) -> BatchResult:
    """Check the budget, claim one batch and settle every packet in it; a stop signal ends the batch and the drain."""
    try:
        ctx.adjudicator.before_claim()
        packets = _claim(ctx)
    except StopDrain as stop:
        return BatchResult(0, stop)
    tally.batches += 1
    tally.claimed += len(packets)
    return BatchResult(len(packets), _settle(ctx, packets, tally))


def _claim(ctx: ResolveContext) -> list[ClaimedPacket]:
    with refusals_as_stops():
        return ctx.api.claim(ctx.max_tasks).items


def _settle(ctx: ResolveContext, packets: list[ClaimedPacket], tally: Tally) -> StopDrain | None:
    for packet in packets:
        try:
            _settle_one(ctx, packet, tally)
        except StopDrain as stop:
            return stop
    return None


def _settle_one(ctx: ResolveContext, packet: ClaimedPacket, tally: Tally) -> None:
    verdict = ctx.adjudicator.verdict(packet, tally)
    if verdict is None:
        tally.record(FAILED)
        return
    item = CompleteItem(task_id=packet.task_id, verdict=verdict_payload(verdict))
    with refusals_as_stops():
        answer = ctx.api.complete([item])
    for result in answer.items:
        tally.record(_label(result))


def _label(result: ItemResult) -> str:
    return COMPLETED if result.outcome == "applied" else FAILED
