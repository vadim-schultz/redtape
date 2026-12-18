"""The embedding-stored hook: a stored canonical-locale vector queues its candidate for resolution."""

from __future__ import annotations

from typing import Any

from app.features.search.services.complete import EmbeddingCompletion, EmbeddingStored
from app.features.search.services.resolution_subscriber import enqueue_resolution_on_embedded
from app.models.resolution import ResolutionTask
from app.models.search import CANONICAL_LOCALE, EmbeddingTask, WorkTaskStatus
from app.schema.search.machine import EmbeddingCompleteItem, EmbeddingOutcome
from app.shared.object_store import InMemoryObjectStore
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from embedding_support import MODEL, claimed_by, current_hash, make_key, queued, unit_vector
from features.resolution.controllers.support import (
    make_queue,
    open_task_count,
    open_task_for,
    task_for,
)
from features.resolution.repositories.support import TEXT_HASH
from search_support import search_store
from test_discovery_machine_api import _issue_key
from test_discovery_machine_api import client as client  # noqa: F401

BASE = "/api/v1/discovery/machine/embeddings"


def test_embedding_completion_enqueues_one_open_task(db_session: Session) -> None:
    """Happy path: a stored German vector leaves one open resolution task for its candidate, at the stored hash."""
    candidate, task = queued(db_session, "Kindergeldantrag")
    key = make_key(db_session, "hook-happy")
    claimed_by(db_session, task, key)
    hook = enqueue_resolution_on_embedded(make_queue(db_session))
    completion = EmbeddingCompletion(db_session, subscribers=(hook,), object_store=search_store())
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


def _claim(client: TestClient[Litestar], headers: dict[str, str]) -> list[dict[str, Any]]:
    """Lease the ready embedding tasks through the real claim route and return the claimed items."""
    response = client.post(f"{BASE}/claim", json={"limit": 5, "model": MODEL}, headers=headers)
    assert response.status_code == 200
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def _complete(client: TestClient[Litestar], headers: dict[str, str], item: dict[str, Any]) -> dict[str, Any]:
    """Post the vector for one claimed item through the real completion route and return its result."""
    body = {
        "items": [{"task_id": item["task_id"], "text_hash": item["text_hash"], "model": MODEL, "vector": unit_vector()}]
    }
    response = client.post(f"{BASE}/complete", json=body, headers=headers)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()["items"][0]
    return result


def test_completion_route_enqueues_one_open_resolution_task(
    client: TestClient[Litestar],
    search_route_store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    """Happy path: a German vector posted through the embedding route queues its candidate once for resolution."""
    candidate, _ = queued(db_session, "Kindergeldantrag")
    headers = {"X-API-Key": _issue_key(db_session)}
    (item,) = _claim(client, headers)

    result = _complete(client, headers, item)

    assert result["outcome"] == "stored"
    assert open_task_count(db_session, candidate.id) == 1
    assert open_task_for(db_session, candidate.id).text_hash == item["text_hash"]


def test_second_completion_at_the_same_text_enqueues_nothing_new(
    client: TestClient[Litestar],
    search_route_store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    """Negative path: a second vector at the same text, posted through the route, leaves the one open task alone."""
    candidate, _ = queued(db_session, "Kindergeldantrag")
    headers = {"X-API-Key": _issue_key(db_session)}
    (first,) = _claim(client, headers)
    _complete(client, headers, first)
    db_session.add(
        EmbeddingTask(
            candidate_id=candidate.id,
            model=MODEL,
            locale=CANONICAL_LOCALE,
            text_hash=first["text_hash"],
            status=WorkTaskStatus.PENDING,
        )
    )
    db_session.flush()
    (second,) = _claim(client, headers)

    result = _complete(client, headers, second)

    assert result["outcome"] == "stored"
    assert open_task_count(db_session, candidate.id) == 1
    rows = db_session.scalars(select(ResolutionTask).where(ResolutionTask.candidate_id == candidate.id)).all()
    assert len(rows) == 1
