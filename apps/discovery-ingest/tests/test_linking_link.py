"""``items link``: the loop writes the decision of each due entry, and stops on quota, approval change or a cap (D2, step 9)."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Mapping, Sequence

import pytest
from discovery_ingest.client.errors import DiscoveryMachineApiError
from discovery_ingest.extract.llm.errors import LlmQuotaExceeded
from discovery_ingest.items.models import EntryDecisionPut, EntryDecisionRead, EntryRead
from discovery_ingest.linking.decide import LinkModels
from discovery_ingest.linking.due import candidates_sha256
from discovery_ingest.linking.link_run import LinkPorts, approval_outcome, run_link

from linking_fakes import INPUTS, FakeRetrieval, doc_id

VERSION = "link-0123456789ab"


def _sha(text: str) -> str:
    """Return the SHA-256 of an entry text, as the API keys an entry."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entry(text: str, decision: EntryDecisionRead | None = None) -> EntryRead:
    """Return one entry as the API serves it, with or without a decision."""
    return EntryRead(text_sha256=_sha(text), text=text, service_count=1, decision=decision)


class FakeSink:
    """Store decisions in memory; a text in ``statuses`` answers its refusal status instead."""

    def __init__(self, statuses: Mapping[str, int] | None = None) -> None:
        self._statuses = dict(statuses or {})
        self.puts: list[tuple[str, EntryDecisionPut]] = []

    def put_decision(self, text_sha256: str, body: EntryDecisionPut) -> EntryDecisionRead:
        """Refuse with the status of the text, or store the decision and echo it back."""
        if text_sha256 in self._statuses:
            raise DiscoveryMachineApiError(self._statuses[text_sha256], "refused")
        self.puts.append((text_sha256, body))
        return EntryDecisionRead(
            linker_version=body.linker_version,
            candidates_sha256=body.candidates_sha256,
            outcome=body.outcome,
            attempts=body.attempts,
            link_count=len(body.links),
        )


class ScriptedChooser:
    """Answer each entry with its scripted value: numbers, ``None`` for an invalid reply, or an error to raise."""

    def __init__(self, model: str, answers: Mapping[str, tuple[int, ...] | None | Exception]) -> None:
        self.model = model
        self._answers = dict(answers)
        self.calls: list[str] = []

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Return the scripted answer for ``entry``, raising it when it is an error."""
        self.calls.append(entry)
        answer = self._answers.get(entry, ())
        if isinstance(answer, Exception):
            raise answer
        return answer


def _ports(
    names: Mapping[str, Sequence[str]],
    answers: Mapping[str, tuple[int, ...] | None | Exception],
    sink: FakeSink,
) -> tuple[LinkPorts, FakeRetrieval, ScriptedChooser, ScriptedChooser]:
    """Return the ports with a fake sink, retrieval and both models, and the fakes themselves."""
    retrieval = FakeRetrieval(names)
    finder = ScriptedChooser(INPUTS.finder_model, answers)
    confirmer = ScriptedChooser(INPUTS.confirm_model, answers)
    ports = LinkPorts(
        sink=sink,
        candidates=retrieval,
        models=LinkModels(finder=finder, confirmer=confirmer),
        linker_version=VERSION,
    )
    return ports, retrieval, finder, confirmer


def test_link_writes_confirmed_links_and_empty_decisions() -> None:
    """Happy path: a confirmed link is stored with both model names, and an entry with no link gets an empty decision."""
    sink = FakeSink()
    ports, _, _, _ = _ports({"e0": ["Alpha", "Beta"], "e1": ["Gamma"]}, {"e0": (1,)}, sink)

    report = run_link([_entry("e0"), _entry("e1")], ports, max_entries=None)

    assert (report.entries, report.due, report.decided, report.links) == (2, 2, 2, 1)
    assert (report.invalid, report.failed, report.gone, report.stop_reason) == (0, 0, 0, "completed")
    stored = dict(sink.puts)
    link = stored[_sha("e0")]
    assert [(item.document_id, item.finder_model, item.confirmer_model) for item in link.links] == [
        (doc_id("Alpha"), INPUTS.finder_model, INPUTS.confirm_model)
    ]
    assert stored[_sha("e1")].links == []
    assert stored[_sha("e1")].outcome == "decided"


def test_link_skips_an_entry_whose_decision_still_holds() -> None:
    """Happy path: an entry decided with this version and the same candidates is not due, and no model is called for it."""
    held = EntryDecisionRead(
        linker_version=VERSION,
        candidates_sha256=_candidates_hash(["Alpha"]),
        outcome="decided",
        attempts=1,
        link_count=0,
    )
    sink = FakeSink()
    ports, _, finder, _ = _ports({"e0": ["Alpha"]}, {}, sink)

    report = run_link([_entry("e0", held)], ports, max_entries=None)

    assert (report.entries, report.due, report.decided) == (1, 0, 0)
    assert finder.calls == []
    assert sink.puts == []


def test_link_stops_on_quota() -> None:
    """Negative path: a quota error stops the run at that entry; no later entry gets a model call or a decision."""
    sink = FakeSink()
    answers: dict[str, tuple[int, ...] | None | Exception] = {"e1": LlmQuotaExceeded("quota")}
    ports, _, finder, _ = _ports({"e0": ["Alpha"], "e1": ["Beta"], "e2": ["Gamma"]}, answers, sink)

    report = run_link([_entry("e0"), _entry("e1"), _entry("e2")], ports, max_entries=None)

    assert report.stop_reason == "quota exceeded"
    assert report.decided == 1
    assert finder.calls == ["e0", "e1"]
    assert [text for text, _ in sink.puts] == [_sha("e0")]


def test_link_stores_an_invalid_reply_with_its_attempt() -> None:
    """Negative path: an unreadable reply is stored as invalid with one attempt, and counts as invalid, not as failed."""
    sink = FakeSink()
    ports, _, _, _ = _ports({"e0": ["Alpha"]}, {"e0": None}, sink)

    report = run_link([_entry("e0")], ports, max_entries=None)

    assert (report.invalid, report.decided, report.failed) == (1, 0, 0)
    assert sink.puts[0][1].outcome == "invalid"
    assert sink.puts[0][1].attempts == 1


def test_link_counts_a_gone_entry_and_goes_on() -> None:
    """Negative path: a 404 on the write means that the text has no row any more; it is counted as gone and the run goes on."""
    sink = FakeSink(statuses={_sha("e0"): 404})
    ports, _, _, _ = _ports({"e0": ["Alpha"], "e1": ["Beta"]}, {}, sink)

    report = run_link([_entry("e0"), _entry("e1")], ports, max_entries=None)

    assert (report.gone, report.decided, report.stop_reason) == (1, 1, "completed")


def test_link_stops_when_the_approval_changes() -> None:
    """Negative path: a 409 on the write means that the approval changed; the run stops and reads no further entry."""
    sink = FakeSink(statuses={_sha("e0"): 409})
    ports, _, finder, _ = _ports({"e0": ["Alpha"], "e1": ["Beta"]}, {}, sink)

    report = run_link([_entry("e0"), _entry("e1")], ports, max_entries=None)

    assert report.stop_reason == "approval changed"
    assert finder.calls == ["e0"]


def test_link_stops_at_the_cap_when_entries_remain_due() -> None:
    """Negative path: with a cap of one, the run decides one due entry and names the cap as its stop reason."""
    sink = FakeSink()
    ports, _, finder, _ = _ports({"e0": ["Alpha"], "e1": ["Beta"]}, {}, sink)

    report = run_link([_entry("e0"), _entry("e1")], ports, max_entries=1)

    assert (report.decided, report.stop_reason) == (1, "max entries reached")
    assert finder.calls == ["e0"]


@pytest.mark.parametrize(
    ("current", "approved", "outcome"),
    [
        (VERSION, VERSION, "approved"),
        (VERSION, None, "unset"),
        (VERSION, "link-ffffffffffff", "differs"),
    ],
    ids=["same", "unset", "other"],
)
def test_approval_outcome_names_the_three_states(current: str, approved: str | None, outcome: str) -> None:
    """Happy and negative path: only the approved version is written; an unset or other version is named as such."""
    assert approval_outcome(approved, current) == outcome


def _candidates_hash(names: Sequence[str]) -> str:
    """Return the candidate hash of the names, as the decision key computes it."""
    return candidates_sha256(doc_id(name) for name in names)


class GaugedChooser:
    """Answer the first pick of every call, and count the calls in flight; the first ``waiting`` calls meet at ``barrier``."""

    def __init__(self, model: str, barrier: threading.Barrier, waiting: int) -> None:
        self.model = model
        self._barrier = barrier
        self._waiting = waiting
        self._lock = threading.Lock()
        self._arrivals = 0
        self._active = 0
        self.peak = 0

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...]:
        """Count this call as in flight, wait at the barrier when it is one of the first, and answer the first name."""
        with self._lock:
            self._arrivals += 1
            arrival = self._arrivals
            self._active += 1
            self.peak = max(self.peak, self._active)
        try:
            if arrival <= self._waiting:
                self._barrier.wait()
            return (1,)
        finally:
            with self._lock:
                self._active -= 1


def test_three_entries_are_in_flight_at_once_and_never_more() -> None:
    """Happy path: with three workers, three finder calls meet at a barrier together, and never a fourth call runs beside them."""
    barrier = threading.Barrier(3, timeout=5)
    finder = GaugedChooser(INPUTS.finder_model, barrier, waiting=3)
    retrieval = FakeRetrieval({f"e{number}": ["Alpha"] for number in range(6)})
    ports = LinkPorts(
        sink=FakeSink(),
        candidates=retrieval,
        models=LinkModels(finder=finder, confirmer=ScriptedChooser(INPUTS.confirm_model, {})),
        linker_version=VERSION,
    )
    entries = [_entry(f"e{number}") for number in range(6)]

    report = run_link(entries, ports, max_entries=None, concurrency=3)

    assert finder.peak == 3
    assert (report.decided, report.stop_reason) == (6, "completed")
