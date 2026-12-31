"""Failed discovery tasks: the failure class is persisted, and only transient failures return after the cooldown."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.features.discovery.repositories import DiscoveryRepository, TaskTarget
from app.features.discovery.services.task_queue import TaskQueue
from app.main import create_app
from app.models.api_key import ApiKey
from app.models.discovery import CatalogueService, DiscoveryTask, DiscoveryTaskKind, DiscoveryTaskStatus
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from discovery_support import _catalogue

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
FETCH = (DiscoveryTaskKind.FETCH_URL,)


def _row(session: Session, task_id: uuid.UUID) -> DiscoveryTask:
    row = session.get(DiscoveryTask, task_id)
    assert row is not None
    return row


def _key(session: Session) -> ApiKey:
    key = ApiKey(name="requeue", key_hash=uuid.uuid4().hex * 2, key_prefix=uuid.uuid4().hex[:8])
    session.add(key)
    session.flush()
    return key


def _failed(
    session: Session,
    catalogue: CatalogueService,
    *,
    failure_class: str | None,
    age: timedelta,
    attempts: int = 3,
    kind: DiscoveryTaskKind = DiscoveryTaskKind.FETCH_URL,
) -> DiscoveryTask:
    """Return a failed task of ``kind`` whose last failure is ``age`` old, with ``failure_class`` recorded."""
    target = TaskTarget(
        catalogue_service_id=catalogue.id,
        kind=kind,
        target_url=f"https://example.gov/{uuid.uuid4().hex}",
    )
    task = DiscoveryRepository(session).insert_task(target)
    task.status = DiscoveryTaskStatus.FAILED
    task.failure_class = failure_class
    task.attempt_count = attempts
    task.last_error = "http 503"
    task.updated_at = NOW - age
    session.flush()
    return task


def _requeue(session: Session, *, limit: int = 50) -> int:
    return TaskQueue(DiscoveryRepository(session), None).requeue_transient(limit=limit, now=NOW)


def _claimed_fetch(session: Session, catalogue: CatalogueService) -> DiscoveryTask:
    """Enqueue one fetch task for ``catalogue`` and claim it to a fresh key."""
    queue = TaskQueue(DiscoveryRepository(session), None)
    task = queue.enqueue(
        TaskTarget(
            catalogue_service_id=catalogue.id,
            kind=DiscoveryTaskKind.FETCH_URL,
            target_url=f"https://example.gov/{uuid.uuid4().hex}",
        )
    ).task
    queue.claim_pending(api_key=_key(session), limit=1, now=NOW, kinds=FETCH)
    return task


def test_a_permanent_failure_and_a_login_wall_are_never_requeued(db_session: Session) -> None:
    """discovery requeue · negative: permanent, login_wall, robots, not_found and unrecorded failures stay failed."""
    catalogue = _catalogue(db_session)
    kept = [
        _failed(db_session, catalogue, failure_class=failure_class, age=timedelta(hours=30))
        for failure_class in ("permanent", "login_wall", "robots", "not_found", None)
    ]
    transient = _failed(db_session, catalogue, failure_class="transient", age=timedelta(hours=30))

    requeued = _requeue(db_session)

    assert requeued == 1
    assert {_row(db_session, task.id).status for task in kept} == {DiscoveryTaskStatus.FAILED}
    assert _row(db_session, transient.id).status is DiscoveryTaskStatus.PENDING


def test_a_transient_failure_is_requeued_only_after_the_cooldown(db_session: Session) -> None:
    """discovery requeue · happy: a transient failure 25 h old returns; one 2 h old waits."""
    catalogue = _catalogue(db_session)
    due = _failed(db_session, catalogue, failure_class="transient", age=timedelta(hours=25))
    early = _failed(db_session, catalogue, failure_class="transient", age=timedelta(hours=2))

    requeued = _requeue(db_session)

    assert requeued == 1
    assert _row(db_session, due.id).status is DiscoveryTaskStatus.PENDING
    assert _row(db_session, early.id).status is DiscoveryTaskStatus.FAILED


def test_a_requeued_task_starts_with_a_fresh_attempt_count(db_session: Session) -> None:
    """discovery requeue · happy: attempt_count is 0 and the last error stays for the operator."""
    catalogue = _catalogue(db_session)
    task = _failed(db_session, catalogue, failure_class="transient", age=timedelta(hours=25), attempts=3)

    _requeue(db_session)

    refreshed = _row(db_session, task.id)
    assert refreshed.attempt_count == 0
    assert refreshed.status is DiscoveryTaskStatus.PENDING
    assert refreshed.last_error == "http 503"


def test_a_failure_class_is_stored_with_the_failure(db_session: Session) -> None:
    """discovery fail · happy: the class the worker sends is persisted on the task."""
    catalogue = _catalogue(db_session)
    task = _claimed_fetch(db_session, catalogue)

    TaskQueue(DiscoveryRepository(db_session), None).fail(
        task.id, "robots.txt disallows", retryable=False, now=NOW, failure_class="robots"
    )

    assert _row(db_session, task.id).failure_class == "robots"


def test_a_failure_without_a_class_stores_none_and_is_never_requeued(db_session: Session) -> None:
    """discovery fail · negative: a worker that sends no class leaves the row unclassified, so it is not requeued."""
    catalogue = _catalogue(db_session)
    task = _claimed_fetch(db_session, catalogue)
    TaskQueue(DiscoveryRepository(db_session), None).fail(task.id, "http 503", retryable=False, now=NOW)
    _row(db_session, task.id).updated_at = NOW - timedelta(hours=30)
    db_session.flush()

    assert _row(db_session, task.id).failure_class is None
    assert _requeue(db_session) == 0


REQUEUE_URL = "/api/v1/discovery/machine/tasks/requeue-transient"


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def _issue_key(db_session: Session) -> str:
    service = ApiKeyService(ApiKeyRepository(db_session))
    key = service.issue("discovery-ingest")
    service.verify(key)
    db_session.flush()
    return key


def test_transient_requeue_takes_only_the_named_kinds(client: TestClient[Litestar], db_session: Session) -> None:
    """discovery requeue · happy: a named kind returns to pending and another transient kind stays failed."""
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    named = _failed(
        db_session, catalogue, failure_class="transient", age=timedelta(hours=25), kind=DiscoveryTaskKind.RENDER_PAGE
    )
    other = _failed(
        db_session, catalogue, failure_class="transient", age=timedelta(hours=25), kind=DiscoveryTaskKind.LLM_EXTRACT
    )

    response = client.post(REQUEUE_URL, json={"limit": 50, "kinds": ["render_page"]}, headers={"X-API-Key": key})

    assert response.status_code == 200
    assert response.json() == {"requeued": 1}
    assert _row(db_session, named.id).status is DiscoveryTaskStatus.PENDING
    assert _row(db_session, other.id).status is DiscoveryTaskStatus.FAILED


def test_an_empty_kinds_list_is_refused_without_side_effects(client: TestClient[Litestar], db_session: Session) -> None:
    """discovery requeue · negative: an empty kinds list is a validation error and changes no row."""
    key = _issue_key(db_session)
    failed = _failed(
        db_session,
        _catalogue(db_session),
        failure_class="transient",
        age=timedelta(hours=25),
        kind=DiscoveryTaskKind.RENDER_PAGE,
    )

    response = client.post(REQUEUE_URL, json={"limit": 50, "kinds": []}, headers={"X-API-Key": key})

    assert response.status_code == 422
    assert _row(db_session, failed.id).status is DiscoveryTaskStatus.FAILED
