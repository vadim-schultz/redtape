"""HTTP behaviour of the flow's stage tasks: the task counts of each stage's kinds and its newest failed tasks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.models.discovery import CatalogueService, DiscoveryTask, DiscoveryTaskKind, DiscoveryTaskStatus
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_flow_route import _admin_headers, _catalogue, _stage
from test_discovery_flow_route import client as client  # noqa: F401

FLOW_URL = "/api/v1/discovery/admin/flow"
QUEUE_STAGES = ("embed", "card_translation", "page_translation")
BASE_TIME = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
FAILURE_KEYS = {"id", "kind", "source", "target_url", "attempt_count", "result_note", "updated_at"}


def _task(
    session: Session,
    catalogue: CatalogueService,
    kind: DiscoveryTaskKind,
    status: DiscoveryTaskStatus,
    *,
    updated_at: datetime = BASE_TIME,
    result_note: str | None = None,
) -> DiscoveryTask:
    task = DiscoveryTask(
        catalogue_service_id=catalogue.id,
        kind=kind,
        target_url="https://example.gov/service",
        status=status,
        updated_at=updated_at,
        result_note=result_note,
    )
    session.add(task)
    session.flush()
    return task


def test_flow_stage_reports_task_counts_of_its_kinds(client: TestClient[Litestar], db_session: Session) -> None:
    catalogue = _catalogue(db_session)
    _task(db_session, catalogue, DiscoveryTaskKind.FETCH_URL, DiscoveryTaskStatus.PENDING)
    _task(db_session, catalogue, DiscoveryTaskKind.ENRICH_METADATA, DiscoveryTaskStatus.CLAIMED)
    _task(db_session, catalogue, DiscoveryTaskKind.HARVEST_PAYLOAD, DiscoveryTaskStatus.COMPLETED)
    _task(db_session, catalogue, DiscoveryTaskKind.FETCH_URL, DiscoveryTaskStatus.FAILED)
    _task(db_session, catalogue, DiscoveryTaskKind.RENDER_PAGE, DiscoveryTaskStatus.PENDING)

    body = client.get(FLOW_URL, headers=_admin_headers()).json()

    assert _stage(body, "seed")["tasks"] == {"total": 4, "pending": 1, "claimed": 1, "completed": 1, "failed": 1}
    assert _stage(body, "render")["tasks"] == {"total": 1, "pending": 1, "claimed": 0, "completed": 0, "failed": 0}


def test_flow_queue_stage_reports_null_task_counts(client: TestClient[Litestar]) -> None:
    body = client.get(FLOW_URL, headers=_admin_headers()).json()

    assert [_stage(body, stage_id)["tasks"] for stage_id in QUEUE_STAGES] == [None, None, None]


def test_flow_recent_failures_list_newest_failed_tasks_first(client: TestClient[Litestar], db_session: Session) -> None:
    catalogue = _catalogue(db_session)
    failed = [
        _task(
            db_session,
            catalogue,
            DiscoveryTaskKind.FETCH_URL,
            DiscoveryTaskStatus.FAILED,
            updated_at=BASE_TIME + timedelta(minutes=minute),
            result_note=f"attempt {minute}",
        )
        for minute in range(25)
    ]

    body = client.get(FLOW_URL, headers=_admin_headers()).json()

    failures = _stage(body, "seed")["recent_failures"]
    assert [item["id"] for item in failures] == [str(task.id) for task in reversed(failed[5:])]
    assert set(failures[0]) == FAILURE_KEYS
    assert failures[0]["source"] == "govdata"
    assert failures[0]["result_note"] == "attempt 24"


def test_flow_recent_failures_exclude_completed_and_pending_tasks(
    client: TestClient[Litestar], db_session: Session
) -> None:
    catalogue = _catalogue(db_session)
    _task(db_session, catalogue, DiscoveryTaskKind.FETCH_URL, DiscoveryTaskStatus.COMPLETED)
    _task(db_session, catalogue, DiscoveryTaskKind.FETCH_URL, DiscoveryTaskStatus.PENDING)

    body = client.get(FLOW_URL, headers=_admin_headers()).json()

    assert _stage(body, "seed")["recent_failures"] == []
