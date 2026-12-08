"""Claim and lease: a claim leases a packet of the ambiguous band, and an expired lease cannot complete."""

from __future__ import annotations

from datetime import timedelta

from app.models.resolution import DocumentMember
from app.models.search import WorkTaskStatus
from sqlalchemy.orm import Session

from features.resolution.controllers.support import (
    NOW,
    ambiguous_candidate,
    make_queue,
    new_key_id,
    task_for,
    verdict_item,
)
from features.resolution.repositories.support import EMBEDDING_MODEL, TEXT_HASH
from features.resolution.services.support import row_counts


def test_claim_leases_a_packet(db_session: Session) -> None:
    """Happy path: a candidate in the ambiguous band is claimed as a packet of five documents, with a lease."""
    candidate, documents = ambiguous_candidate(db_session)
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)

    response = queue.claim(key_id, limit=5)

    (item,) = response.items
    assert item.candidate_id == candidate.id
    assert [entry.document_id for entry in item.documents] == [document.id for document in documents[:5]]
    assert item.lease_expires_at == NOW + timedelta(minutes=15)
    task = task_for(db_session, candidate.id)
    assert (task.status, task.claimed_by_api_key_id) == (WorkTaskStatus.CLAIMED, key_id)


def test_expired_lease_cannot_complete(db_session: Session) -> None:
    """Negative path: a verdict posted after the lease ran out is rejected, and writes no membership or task change."""
    candidate, documents = ambiguous_candidate(db_session)
    claim_queue = make_queue(db_session)
    claim_queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    key_id = new_key_id(db_session)
    (item,) = claim_queue.claim(key_id, limit=5).items
    task = task_for(db_session, candidate.id)
    before = row_counts(db_session)
    late_queue = make_queue(db_session, at=NOW + timedelta(minutes=16))

    response = late_queue.complete(
        key_id, [verdict_item(task, {"verdict": "accept", "document_id": str(documents[0].id)})]
    )

    (result,) = response.items
    assert (result.task_id, result.outcome, result.reason) == (task.id, "rejected", "lease expired")
    assert db_session.get(DocumentMember, candidate.id) is None
    assert row_counts(db_session) == before
    assert (task.status, item.task_id) == (WorkTaskStatus.CLAIMED, task.id)
