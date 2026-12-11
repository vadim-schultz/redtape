"""Settle a batch of resolution packets and summary tasks and post each result; a stop ends the batch."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final, TypeVar

from discovery_ingest.extract.llm.errors import LlmError
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.adjudicate import Adjudicator
from discovery_ingest.resolution.api import ResolutionAPI
from discovery_ingest.resolution.models import (
    ClaimedPacket,
    ClaimedSummaryTask,
    CompleteItem,
    ItemResult,
    SummaryBlocked,
    SummaryCompleteItem,
    SummaryResult,
    SummaryText,
)
from discovery_ingest.resolution.summary import synthesise_summary
from discovery_ingest.resolution.verdict import verdict_payload
from discovery_ingest.worker.batch import BatchResult
from discovery_ingest.worker.lease_settle import refusals_as_stops
from discovery_ingest.worker.stop import StopDrain
from discovery_ingest.worker.tally import COMPLETED, FAILED, Tally

BLOCKED_REASON: Final = "summary output is unreadable or breaks the summary guard"
"""The reason a blocked summary carries; it names the rule and never the summary text."""
T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class ResolveContext:
    """Everything one resolution drain shares across batches; ``summarizer`` of ``None`` leaves summaries unclaimed."""

    api: ResolutionAPI
    adjudicator: Adjudicator
    max_tasks: int
    summarizer: VerdictModel | None = None


@dataclass(frozen=True, slots=True)
class SummaryStep:
    """What one summary settle needs: the API it posts to and the model that writes the summary."""

    api: ResolutionAPI
    model: VerdictModel


def run_resolve_batch(ctx: ResolveContext, tally: Tally) -> BatchResult:
    """Settle one batch of verdict packets, then one of summary tasks; the first stop signal ends the batch."""
    verdicts = _run_verdicts(ctx, tally)
    if verdicts.stop is not None:
        return verdicts
    summaries = _run_summaries(ctx, tally)
    return BatchResult(verdicts.size + summaries.size, summaries.stop)


def _run_verdicts(ctx: ResolveContext, tally: Tally) -> BatchResult:
    """Check the budget, claim one batch of packets and settle every packet in it."""
    try:
        ctx.adjudicator.before_claim()
        packets = _claim(ctx)
    except StopDrain as stop:
        return BatchResult(0, stop)
    tally.batches += 1
    tally.claimed += len(packets)
    return BatchResult(len(packets), _settle_all(packets, lambda packet: _settle_one(ctx, packet, tally)))


def _run_summaries(ctx: ResolveContext, tally: Tally) -> BatchResult:
    """Check the budget, claim one batch of summary tasks and settle each one; with no summarizer, none is claimed."""
    if ctx.summarizer is None:
        return BatchResult(0)
    step = SummaryStep(api=ctx.api, model=ctx.summarizer)
    try:
        ctx.adjudicator.before_claim()
        tasks = _claim_summaries(ctx)
    except StopDrain as stop:
        return BatchResult(0, stop)
    tally.claimed += len(tasks)
    return BatchResult(len(tasks), _settle_all(tasks, lambda task: _settle_summary(step, task, tally)))


def _claim(ctx: ResolveContext) -> list[ClaimedPacket]:
    with refusals_as_stops():
        return ctx.api.claim(ctx.max_tasks).items


def _claim_summaries(ctx: ResolveContext) -> list[ClaimedSummaryTask]:
    with refusals_as_stops():
        return ctx.api.summary_claim(ctx.max_tasks).items


def _settle_all(items: Sequence[T], settle: Callable[[T], None]) -> StopDrain | None:
    """Settle ``items`` in order; the first stop signal ends the settling and is returned."""
    for item in items:
        stop = _stop_raised_by(settle, item)
        if stop is not None:
            return stop
    return None


def _stop_raised_by(settle: Callable[[T], None], item: T) -> StopDrain | None:
    """Return the stop signal ``settle`` raises for ``item``, or ``None`` when it settles ``item`` cleanly."""
    try:
        settle(item)
    except StopDrain as stop:
        return stop
    return None


def _settle_one(ctx: ResolveContext, packet: ClaimedPacket, tally: Tally) -> None:
    verdict = ctx.adjudicator.verdict(packet, tally)
    if verdict is None:
        tally.record(FAILED)
        return
    _post_verdict(ctx.api, CompleteItem(task_id=packet.task_id, verdict=verdict_payload(verdict)), tally)


def _post_verdict(api: ResolutionAPI, item: CompleteItem, tally: Tally) -> None:
    with refusals_as_stops():
        answer = api.complete([item])
    for result in answer.items:
        tally.record(_label(result))


def _settle_summary(step: SummaryStep, task: ClaimedSummaryTask, tally: Tally) -> None:
    """Summarise ``task`` and post its result; a call that fails posts nothing and its lease runs out."""
    tally.llm_calls += 1
    try:
        text = synthesise_summary(step.model, task.excerpts)
    except LlmError:
        tally.record(FAILED)
        return
    _post_summary(step.api, SummaryCompleteItem(task_id=task.task_id, result=_summary_result(text)), tally)


def _post_summary(api: ResolutionAPI, item: SummaryCompleteItem, tally: Tally) -> None:
    with refusals_as_stops():
        answer = api.summary_complete([item])
    for result in answer.items:
        tally.record(_summary_label(item.result, result))


def _summary_result(text: str | None) -> SummaryResult:
    """Return ``text`` as a summary result, or the blocked result when the guard gave no text."""
    if text is None:
        return SummaryBlocked(outcome="blocked", reason=BLOCKED_REASON)
    return SummaryText(outcome="summary", text=text)


def _summary_label(result: SummaryResult, item: ItemResult) -> str:
    """Return the label of a posted summary; a blocked summary fails its task whether or not the API applied it."""
    if isinstance(result, SummaryBlocked):
        return FAILED
    return _label(item)


def _label(result: ItemResult) -> str:
    return COMPLETED if result.outcome == "applied" else FAILED
