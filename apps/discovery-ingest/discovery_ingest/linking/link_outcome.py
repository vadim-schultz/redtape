"""The outcome of each due entry of ``items link``: stored, gone, failed, or an approval change that stops the run (D2, step 9)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from pydantic import BaseModel

from discovery_ingest.client.errors import DiscoveryMachineApiError
from discovery_ingest.items.models import EntryDecisionPut, EntryDecisionRead
from discovery_ingest.linking.ports import DecisionSink


class ApprovalChanged(Exception):
    """The API refused a decision with 409: the approved linker version changed, so the run stops."""


class LinkReport(BaseModel):
    """The one JSON report of a link run: what it read, decided and wrote, and why it stopped."""

    entries: int
    due: int
    decided: int
    links: int
    invalid: int
    failed: int
    gone: int
    stop_reason: str


@dataclass(slots=True)
class Tally:
    """The counts of one run, changed by one handler per entry outcome; the workers of a run share it."""

    entries: int
    due: int = 0
    decided: int = 0
    links: int = 0
    invalid: int = 0
    failed: int = 0
    gone: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def stored(self, decision: EntryDecisionRead) -> None:
        """Count a stored decision: an invalid reply, or a decision with its links."""
        with self._lock:
            if decision.outcome == "invalid":
                self.invalid += 1
            else:
                self.decided += 1
            self.links += decision.link_count

    def gone_entry(self) -> None:
        """Count an entry whose text has no row any more; the run goes on."""
        with self._lock:
            self.gone += 1

    def failed_entry(self) -> None:
        """Count an entry whose decision the API refused for a reason other than gone or approval."""
        with self._lock:
            self.failed += 1

    def report(self, stop_reason: str) -> LinkReport:
        """Return the report of the counts so far, with the reason the run stopped."""
        return LinkReport(
            entries=self.entries,
            due=self.due,
            decided=self.decided,
            links=self.links,
            invalid=self.invalid,
            failed=self.failed,
            gone=self.gone,
            stop_reason=stop_reason,
        )


def store_decision(text_sha256: str, body: EntryDecisionPut, sink: DecisionSink, tally: Tally) -> None:
    """Store one decision and count it; a refusal is counted by its status, and a 409 raises :class:`ApprovalChanged`."""
    try:
        stored = sink.put_decision(text_sha256, body)
    except DiscoveryMachineApiError as refused:
        _refused(refused, tally)
        return
    tally.stored(stored)


def _refused(refused: DiscoveryMachineApiError, tally: Tally) -> None:
    """Dispatch a refused write: 404 means the text is gone, 409 stops the run, any other status counts as failed."""
    match refused.status_code:
        case 404:
            tally.gone_entry()
        case 409:
            raise ApprovalChanged(refused.detail)
        case _:
            tally.failed_entry()
