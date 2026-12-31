"""Decide: the finder, then the confirmer; the due rule and the attempts of an invalid reply (D2, step 6)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from discovery_ingest.items.models import EntryDecisionRead
from discovery_ingest.linking.decide import LinkModels, decide_entry, decision_body
from discovery_ingest.linking.due import DecisionKey, attempts_after, candidates_sha256, is_due
from discovery_ingest.linking.retrieval import Candidate

ENTRY = "Personalausweis oder Reisepass"
VERSION = "link-0123456789ab"
FIRST, SECOND, THIRD = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
CANDIDATES = [
    Candidate(document_id=FIRST, name="Personalausweis", score=0.9),
    Candidate(document_id=SECOND, name="Reisepass", score=0.8),
    Candidate(document_id=THIRD, name="Meldebescheinigung", score=0.7),
]


class FakeChooser:
    """A model that answers in order; a call past the script fails the test, so a skipped call is proven."""

    def __init__(self, model: str, replies: Sequence[tuple[int, ...] | None]) -> None:
        self.model = model
        self._replies = list(replies)
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Record the question and return the next scripted reply."""
        self.calls.append((entry, tuple(names)))
        if not self._replies:
            raise AssertionError(f"{self.model} was asked more often than the test planned")
        return self._replies.pop(0)


def _prior(outcome: str, *, attempts: int, candidates: str, version: str = VERSION) -> EntryDecisionRead:
    return EntryDecisionRead(
        linker_version=version,
        candidates_sha256=candidates,
        outcome=outcome,
        attempts=attempts,
        link_count=0,
    )


def test_confirmed_intersection_is_the_link() -> None:
    """Happy path: the confirmer gets the same question, and a link is kept only when both models name it."""
    finder = FakeChooser("finder", [(1, 2)])
    confirmer = FakeChooser("confirmer", [(2, 3)])

    verdict = decide_entry(ENTRY, CANDIDATES, LinkModels(finder, confirmer))

    assert verdict.outcome == "decided"
    assert [candidate.document_id for candidate in verdict.links] == [SECOND]
    assert confirmer.calls == finder.calls == [(ENTRY, ("Personalausweis", "Reisepass", "Meldebescheinigung"))]


def test_no_finder_link_means_no_confirmer_call() -> None:
    """Negative path: a finder that names nothing decides the entry with no link, and the confirmer is not asked."""
    finder = FakeChooser("finder", [()])
    confirmer = FakeChooser("confirmer", [])

    verdict = decide_entry(ENTRY, CANDIDATES, LinkModels(finder, confirmer))

    assert verdict.outcome == "decided"
    assert verdict.links == ()
    assert confirmer.calls == []


def test_an_invalid_reply_is_stored_with_one_more_attempt() -> None:
    """Negative path: an invalid reply is stored as invalid with no link, one attempt more than the earlier one."""
    candidates = candidates_sha256([candidate.document_id for candidate in CANDIDATES])
    models = LinkModels(FakeChooser("finder", [None]), FakeChooser("confirmer", []))
    verdict = decide_entry(ENTRY, CANDIDATES, models)
    key = DecisionKey(VERSION, candidates)

    again = decision_body(verdict, key, _prior("invalid", attempts=1, candidates=candidates))
    first = decision_body(verdict, key, None)

    assert verdict.outcome == "invalid"
    assert (again.outcome, again.attempts, again.links) == ("invalid", 2, [])
    assert first.attempts == 1


def test_a_new_candidate_makes_a_decided_entry_due() -> None:
    """Happy path: a decided entry is due again when its candidate list changed or its version did."""
    before = candidates_sha256([FIRST, SECOND])
    after = candidates_sha256([FIRST, SECOND, THIRD])
    decided = _prior("decided", attempts=1, candidates=before)

    assert is_due(decided, DecisionKey(VERSION, after)) is True
    other_version = _prior("decided", attempts=1, candidates=before, version="link-ffffffffffff")
    assert is_due(other_version, DecisionKey(VERSION, before)) is True


def test_an_unchanged_entry_and_a_third_invalid_reply_are_not_due() -> None:
    """Negative path: an unchanged decision is not due, and an invalid reply asked three times is not due either."""
    candidates = candidates_sha256([FIRST, SECOND])
    key = DecisionKey(VERSION, candidates)

    assert is_due(_prior("decided", attempts=1, candidates=candidates), key) is False
    assert is_due(_prior("invalid", attempts=3, candidates=candidates), key) is False
    assert is_due(_prior("invalid", attempts=2, candidates=candidates), key) is True
    assert attempts_after(None, key) == 1
    assert attempts_after(_prior("invalid", attempts=2, candidates=candidates), key) == 3
