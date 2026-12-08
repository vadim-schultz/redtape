"""The embedding-stored hook: a stored canonical-locale vector queues its candidate for resolution."""

from __future__ import annotations

from app.features.search.services.complete import EmbeddingCompletion, EmbeddingStored
from app.features.search.services.resolution_subscriber import enqueue_resolution_on_embedded
from app.schema.search.machine import EmbeddingCompleteItem, EmbeddingOutcome
from sqlalchemy.orm import Session

from embedding_support import MODEL, claimed_by, current_hash, make_key, queued, unit_vector
from features.resolution.controllers.support import make_queue, open_task_count, task_for
from features.resolution.repositories.support import TEXT_HASH


def test_embedding_completion_enqueues_one_open_task(db_session: Session) -> None:
    """Happy path: a stored German vector leaves one open resolution task for its candidate, at the stored hash."""
    candidate, task = queued(db_session, "Kindergeldantrag")
    key = make_key(db_session, "hook-happy")
    claimed_by(db_session, task, key)
    hook = enqueue_resolution_on_embedded(make_queue(db_session))
    completion = EmbeddingCompletion(db_session, subscribers=(hook,))
    item = EmbeddingCompleteItem(
        task_id=task.id, text_hash=current_hash(db_session, task), model=MODEL, vector=unit_vector()
    )

    (result,) = completion.complete(key.id, [item])

    assert result.outcome == EmbeddingOutcome.STORED
    assert open_task_count(db_session, candidate.id) == 1
    assert task_for(db_session, candidate.id).text_hash == item.text_hash


def test_a_vector_in_another_locale_queues_nothing(db_session: Session) -> None:
    """Negative path: a stored vector outside the canonical locale leaves the resolution queue unchanged."""
    candidate, _ = queued(db_session, "Kindergeldantrag")
    hook = enqueue_resolution_on_embedded(make_queue(db_session))

    hook(EmbeddingStored(candidate_id=candidate.id, model=MODEL, locale="en", text_hash=TEXT_HASH))

    assert open_task_count(db_session, candidate.id) == 0
