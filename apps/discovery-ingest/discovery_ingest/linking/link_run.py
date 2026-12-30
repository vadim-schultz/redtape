"""The link loop of ``items link``: decide each due entry with the pipeline and store it, and stop on the first error that ends the run (D2, step 9)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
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


def approval_outcome(approved: str | None, current: str) -> ApprovalOutcome:
    """Return whether the API approves nothing, the version of this code, or another version (I4)."""
    if approved is None:
        return "unset"
    return "approved" if approved == current else "differs"


def run_link(entries: Sequence[EntryRead], ports: LinkPorts, *, max_entries: int | None) -> LinkReport:
    """Return the report of one run over ``entries``; an error that ends the run becomes its stop reason."""
    tally = Tally(entries=len(entries))
    try:
        reason = _walk(entries, ports, tally, max_entries)
    except ApprovalChanged:
        reason = "approval changed"
    except LlmError as err:
        reason = _model_stop_reason(err)
    return tally.report(reason)


def _walk(entries: Sequence[EntryRead], ports: LinkPorts, tally: Tally, max_entries: int | None) -> str:
    """Decide each due entry in order, and return the stop reason: completed, or the cap of ``max_entries``."""
    for entry, found in _retrieved(entries, ports.candidates):
        key = DecisionKey(ports.linker_version, candidates_sha256(candidate.document_id for candidate in found))
        if not is_due(entry.decision, key):
            continue
        if max_entries is not None and tally.due >= max_entries:
            return "max entries reached"
        tally.due += 1
        _decide_and_store(entry, found, key, ports, tally)
    return "completed"


def _retrieved(
    entries: Sequence[EntryRead], candidates: CandidateSource
) -> Iterator[tuple[EntryRead, list[Candidate]]]:
    """Yield each entry with its candidates, retrieving one batch of entries per call."""
    for start in range(0, len(entries), RETRIEVAL_BATCH):
        batch = entries[start : start + RETRIEVAL_BATCH]
        found = candidates.candidates_for([entry.text for entry in batch])
        yield from zip(batch, found, strict=True)


def _decide_and_store(
    entry: EntryRead, found: list[Candidate], key: DecisionKey, ports: LinkPorts, tally: Tally
) -> None:
    """Decide one due entry with the pipeline, and store the decision it leads to."""
    verdict = decide_entry(entry.text, found, ports.models)
    store_decision(entry.text_sha256, decision_body(verdict, key, entry.decision), ports.sink, tally)


def _model_stop_reason(err: LlmError) -> str:
    """Return why a model error ends the run: quota, a refused key, or a request that failed its tries."""
    match err:
        case LlmQuotaExceeded():
            return "quota exceeded"
        case LlmAuthError():
            return "auth refused"
        case _:
            return "model request failed"
