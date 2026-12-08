"""Verdicts: an accept joins a document of the packet, a new or abstain verdict makes a singleton, and a bad one changes nothing."""

from __future__ import annotations

from app.models.document import Document
from app.models.resolution import AssignmentMethod, DocumentMember
from app.models.search import WorkTaskStatus
from app.schema.resolution.machine import ResolutionCompleteItem
from sqlalchemy import select
from sqlalchemy.orm import Session

from features.resolution.controllers.support import (
    ambiguous_candidate,
    make_queue,
    new_key_id,
    run_count,
    task_for,
    verdict_item,
)
from features.resolution.repositories.support import EMBEDDING_MODEL, TEXT_HASH
from features.resolution.services.support import row_counts


def test_accept_verdict_applies_membership(db_session: Session) -> None:
    """Happy path: an accept naming a packet document sets the membership, with the adjudicated method."""
    candidate, documents = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    queue.claim(key_id, limit=5)
    task = task_for(db_session, candidate.id)

    response = queue.complete(key_id, [verdict_item(task, {"verdict": "accept", "document_id": str(documents[0].id)})])

    (result,) = response.items
    assert result.outcome == "applied"
    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert (membership.document_id, membership.method) == (documents[0].id, AssignmentMethod.ADJUDICATED)
    assert task.status == WorkTaskStatus.COMPLETED


def test_verdict_naming_a_document_outside_the_packet_is_rejected_with_no_state_change(db_session: Session) -> None:
    """Negative path: an accept naming a live document outside the packet is refused, and no row changes."""
    candidate, documents = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    queue.claim(key_id, limit=5)
    task = task_for(db_session, candidate.id)
    before = row_counts(db_session)
    runs_before = run_count(db_session)

    response = queue.complete(key_id, [verdict_item(task, {"verdict": "accept", "document_id": str(documents[5].id)})])

    (result,) = response.items
    assert (result.outcome, result.reason) == ("rejected", "the document is outside the packet")
    assert db_session.get(DocumentMember, candidate.id) is None
    assert row_counts(db_session) == before
    assert run_count(db_session) == runs_before
    assert task.status == WorkTaskStatus.CLAIMED


def test_new_verdict_creates_a_singleton(db_session: Session) -> None:
    """Happy path: a new verdict makes the candidate its own document, with the singleton method and no merge."""
    candidate, _ = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    queue.claim(key_id, limit=5)
    existing = set(db_session.scalars(select(Document.id)).all())

    response = queue.complete(key_id, [verdict_item(task_for(db_session, candidate.id), {"verdict": "new"})])

    assert [item.outcome for item in response.items] == ["applied"]
    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert (membership.method, membership.document_id not in existing) == (AssignmentMethod.SINGLETON, True)


def test_abstain_verdict_creates_a_singleton(db_session: Session) -> None:
    """Happy path: an abstain verdict also makes the candidate its own document, so no merge is proposed."""
    candidate, _ = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    queue.claim(key_id, limit=5)
    existing = set(db_session.scalars(select(Document.id)).all())

    response = queue.complete(key_id, [verdict_item(task_for(db_session, candidate.id), {"verdict": "abstain"})])

    assert [item.outcome for item in response.items] == ["applied"]
    membership = db_session.get(DocumentMember, candidate.id)
    assert membership is not None
    assert (membership.method, membership.document_id not in existing) == (AssignmentMethod.SINGLETON, True)


def test_invalid_verdict_is_refused_before_any_state_change(db_session: Session) -> None:
    """Negative path: a verdict outside the discriminated union is refused with no membership, run or task change."""
    candidate, _ = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    queue.claim(key_id, limit=5)
    task = task_for(db_session, candidate.id)
    before = row_counts(db_session)
    runs_before = run_count(db_session)

    response = queue.complete(key_id, [ResolutionCompleteItem(task_id=task.id, verdict={"verdict": "maybe"})])

    (result,) = response.items
    assert (result.outcome, result.reason) == ("rejected", "invalid verdict")
    assert row_counts(db_session) == before
    assert run_count(db_session) == runs_before
    assert task.status == WorkTaskStatus.CLAIMED
