"""HTTP behaviour of the flow's translation section: the same per-locale coverage the translation admin route serves."""

from __future__ import annotations

from app.models.search import WorkTaskStatus
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_flow_route import _admin_headers
from test_discovery_flow_route import client as client  # noqa: F401
from translation_support import (
    claimed_by,
    configured_locales,
    enqueuer,
    make_key,
    stored_row,
    task_rows,
    unit_candidate,
    unit_hash,
)

FLOW_URL = "/api/v1/discovery/admin/flow"
COVERAGE_URL = "/api/v1/admin/translations/coverage"
EMPTY_SNAPSHOT = {"translated": 0, "skipped": 0, "stale": 0, "pending": 0, "failed": 0}


def test_flow_reports_translation_coverage_per_locale(client: TestClient[Litestar], db_session: Session) -> None:
    done = unit_candidate(db_session, "Gut")
    replaced = unit_candidate(db_session, "Alt")
    waiting = unit_candidate(db_session, "Neu")
    running = unit_candidate(db_session, "Laufend")
    broken = unit_candidate(db_session, "Kaputt")
    stored_row(db_session, done, "en", unit_hash(db_session, done))
    stored_row(db_session, replaced, "en", "old-hash")
    enqueuer(db_session, ("en",)).enqueue_many([replaced.id, waiting.id, running.id, broken.id])
    tasks = {task.candidate_id: task for task in task_rows(db_session)}
    claimed_by(db_session, tasks[running.id], make_key(db_session))
    tasks[broken.id].status = WorkTaskStatus.FAILED
    db_session.flush()

    headers = _admin_headers()
    flow = client.get(FLOW_URL, headers=headers).json()
    coverage = client.get(COVERAGE_URL, headers=headers).json()

    assert coverage["denominator"] == 5
    assert flow["translation"]["locales"] == coverage["locales"]
    assert flow["translation"]["denominator"] == coverage["denominator"]
    assert flow["translation"]["snapshot_denominator"] == coverage["snapshot_denominator"]


def test_flow_translation_section_is_empty_without_german_cards(client: TestClient[Litestar]) -> None:
    response = client.get(FLOW_URL, headers=_admin_headers())

    assert response.status_code == 200
    translation = response.json()["translation"]
    assert translation["denominator"] == 0
    assert translation["snapshot_denominator"] == 0
    assert [row["locale"] for row in translation["locales"]] == list(configured_locales())
    for row in translation["locales"]:
        assert (row["translated"], row["stale"], row["pending"], row["claimed"], row["failed"]) == (0, 0, 0, 0, 0)
        assert row["snapshot"] == EMPTY_SNAPSHOT
