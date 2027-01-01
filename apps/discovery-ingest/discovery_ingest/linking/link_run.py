"""The link loop of ``items link``: decide the due entries in a pool, store each decision, and stop on the first error that ends the run (D2, steps 9 and 10)."""

from __future__ import annotations

import threading
from collections.abc import Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Literal

from discovery_ingest.extract.llm.errors import LlmAuthError, LlmError, LlmQuotaExceeded
from discovery_ingest.items.models import EntryRead
from discovery_ingest.linking.decide import LinkModels, decide_entry, decision_body
from discovery_ingest.linking.due import DecisionKey, candidates_sha256, is_due
from discovery_ingest.linking.link_outcome import ApprovalChanged, LinkReport, Tally, store_decision
from discovery_ingest.linking.ports import CandidateSource, DecisionSink
from discovery_ingest.linking.retrieval import Candidate

ApprovalOutcome = Literal["unset", "approved", "differs"]
RETRIEVAL_BATCH = 50
"""Entries whose alternatives are embedded in one retrieval call."""


@dataclass(frozen=True, slots=True)
class LinkPorts:
    """What one link run uses: the decision sink, the candidate source, the two models and the linker version."""

    sink: DecisionSink
    candidates: CandidateSource
    models: LinkModels
    linker_version: str


@dataclass(frozen=True, slots=True)
class _Due:
    """One due entry with its candidates, and the decision key that they give it."""

    entry: EntryRead
    found: list[Candidate]
    key: DecisionKey


def approval_outcome(approved: str | None, current: str) -> ApprovalOutcome:
    """Return whether the API approves nothing, the version of this code, or another version (I4)."""
    if approved is None:
        return "unset"
    return "approved" if approved == current else "differs"


def run_link(
    entries: Sequence[EntryRead], ports: LinkPorts, *, max_entries: int | None, concurrency: int = 1
) -> LinkReport:
    """Return the report of one run; ``concurrency`` decisions run at a time, and a stop error starts no further entry."""
    tally = Tally(entries=len(entries))
    due, cap_reason = _collect_due(entries, ports, max_entries)
    tally.due = len(due)
    stop_reason = _run_pool(due, ports, tally, concurrency)
    return tally.report(stop_reason or cap_reason or "completed")


def _collect_due(
    entries: Sequence[EntryRead], ports: LinkPorts, max_entries: int | None
) -> tuple[list[_Due], str | None]:
    """Return the due entries in order, up to ``max_entries``; the second value names the cap when it stopped the list."""
    due: list[_Due] = []
    for entry, found in _retrieved(entries, ports.candidates):
        key = DecisionKey(ports.linker_version, candidates_sha256(candidate.document_id for candidate in found))
        if not is_due(entry.decision, key):
            continue
        if max_entries is not None and len(due) >= max_entries:
            return due, "max entries reached"
        due.append(_Due(entry, found, key))
    return due, None


def _run_pool(due: Sequence[_Due], ports: LinkPorts, tally: Tally, concurrency: int) -> str | None:
    """Decide the due entries in a pool of ``concurrency`` workers, and return the stop reason of the first stop error."""
    stop = threading.Event()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(_decide_and_store, item, ports, tally, stop) for item in due]
    return _stop_reason_of(futures)


def _stop_reason_of(futures: Sequence[Future[None]]) -> str | None:
    """Return the stop reason of the first future, in order, that ended with an error."""
    for future in futures:
        error = future.exception()
        if error is not None:
            return _stop_of(error)
    return None


def _stop_of(error: BaseException) -> str:
    """Return the reason that ``error`` ends the run with; any other error propagates."""
    match error:
        case ApprovalChanged():
            return "approval changed"
        case LlmError():
            return _model_stop_reason(error)
        case _:
            raise error


def _retrieved(
    entries: Sequence[EntryRead], candidates: CandidateSource
) -> Iterator[tuple[EntryRead, list[Candidate]]]:
    """Yield each entry with its candidates, retrieving one batch of entries per call."""
    for start in range(0, len(entries), RETRIEVAL_BATCH):
        batch = entries[start : start + RETRIEVAL_BATCH]
        found = candidates.candidates_for([entry.text for entry in batch])
        yield from zip(batch, found, strict=True)


def _decide_and_store(item: _Due, ports: LinkPorts, tally: Tally, stop: threading.Event) -> None:
    """Decide one due entry and store it, unless a stop error has already ended the run; a stop error sets the flag."""
    if stop.is_set():
        return
    try:
        verdict = decide_entry(item.entry.text, item.found, ports.models)
        store_decision(item.entry.text_sha256, decision_body(verdict, item.key, item.entry.decision), ports.sink, tally)
    except (ApprovalChanged, LlmError):
        stop.set()
        raise


def _model_stop_reason(err: LlmError) -> str:
    """Return why a model error ends the run: quota, a refused key, or a request that failed its tries."""
    match err:
        case LlmQuotaExceeded():
            return "quota exceeded"
        case LlmAuthError():
            return "auth refused"
        case _:
            return "model request failed"
