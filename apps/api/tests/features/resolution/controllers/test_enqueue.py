"""Enqueue: one open resolution task per candidate, and a new one when the text changes after a resolution."""

from __future__ import annotations

from app.models.resolution import ResolutionTask
from app.models.search import WorkTaskStatus
from sqlalchemy.orm import Session

from features.resolution.controllers.support import make_queue, open_task_count, open_task_for, task_for
from features.resolution.repositories.support import EMBEDDING_MODEL, TEXT_HASH, embed, make_jurisdiction, unit_vector
from features.resolution.services.support import make_titled_candidate

OTHER_HASH = "b" * 64
"""A text hash that differs from :data:`TEXT_HASH`, as a changed title does."""


def _finish(session: Session, task: ResolutionTask) -> None:
    """Mark ``task`` completed, the state a settled resolution leaves behind."""
    task.status = WorkTaskStatus.COMPLETED
    session.flush()


def test_duplicate_enqueue_is_idempotent(db_session: Session) -> None:
    """Negative path: a second enqueue at the same hash keeps one open task and reports that nothing was queued."""
    candidate = make_titled_candidate(db_session, make_jurisdiction(db_session), "Kindergeldantrag")
    queue = make_queue(db_session)

    first = queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    second = queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)

    assert (first, second) == (True, False)
    assert open_task_count(db_session, candidate.id) == 1


def test_title_change_after_resolution_enqueues_the_candidate_again(db_session: Session) -> None:
    """Happy path: a changed text hash after a completed resolution queues the candidate again, with the new hash."""
    candidate = make_titled_candidate(db_session, make_jurisdiction(db_session), "Kindergeldantrag")
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    _finish(db_session, task_for(db_session, candidate.id))

    queued = queue.enqueue(candidate.id, EMBEDDING_MODEL, OTHER_HASH)

    assert queued is True
    assert open_task_count(db_session, candidate.id) == 1
    assert open_task_for(db_session, candidate.id).text_hash == OTHER_HASH


def test_unchanged_text_after_resolution_does_not_enqueue_again(db_session: Session) -> None:
    """Negative path: the same hash after a completed resolution queues nothing and keeps the finished task."""
    candidate = make_titled_candidate(db_session, make_jurisdiction(db_session), "Kindergeldantrag")
    queue = make_queue(db_session)
    queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)
    _finish(db_session, task_for(db_session, candidate.id))

    queued = queue.enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)

    assert queued is False
    assert open_task_count(db_session, candidate.id) == 0
    assert task_for(db_session, candidate.id).status == WorkTaskStatus.COMPLETED


def test_enqueue_all_creates_one_task_per_candidate(db_session: Session) -> None:
    """Happy path: enqueue-all queues each embedded candidate once, skips one without a vector, and is idempotent."""
    jurisdiction = make_jurisdiction(db_session)
    embedded = [make_titled_candidate(db_session, jurisdiction, f"Antrag {n}") for n in range(2)]
    for candidate in embedded:
        embed(db_session, candidate, unit_vector(0.5))
    unembedded = make_titled_candidate(db_session, jurisdiction, "Ohne Vektor")
    queue = make_queue(db_session)

    first = queue.enqueue_all(EMBEDDING_MODEL)
    second = queue.enqueue_all(EMBEDDING_MODEL)

    assert (first, second) == (2, 0)
    assert [open_task_count(db_session, candidate.id) for candidate in embedded] == [1, 1]
    assert open_task_count(db_session, unembedded.id) == 0
