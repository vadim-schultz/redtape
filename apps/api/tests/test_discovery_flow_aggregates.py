"""Aggregates of the pipeline flow: catalogue and candidate totals, coverage counters and allotment period and exhausted flag."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import app.features.auth.controllers.guard_session as guard_session_module
import jwt
import pytest
from app.config import settings
from app.features.auth.adapters.jwt import JwtVerifier
from app.features.discovery.domain.budget_resources import BudgetResource
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.budgets import BudgetService
from app.main import create_app
from app.models.discovery import (
    CatalogueService,
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryCandidateStatus,
    DiscoveryDocumentCandidate,
    DiscoveryFetchLog,
    DiscoveryRun,
    DiscoverySource,
    DiscoveryTask,
    DiscoveryTaskKind,
    DiscoveryTaskStatus,
)
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth_support import use_jwt_verifier

FLOW_URL = "/api/v1/discovery/admin/flow"
ISSUER = "https://example.supabase.co/auth/v1"
AUDIENCE = "authenticated"
ADMIN_EMAIL = "discovery-admin@example.com"
ADMIN_SUB = uuid.uuid5(uuid.NAMESPACE_URL, "redtape.test.discovery-admin")
ZERO_TASKS = {"total": 0, "pending": 0, "claimed": 0, "completed": 0, "failed": 0}
COUNTED_MODELS = (CatalogueService, DiscoveryTask, DiscoveryRun)


def _rsa_keypair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private_pem, public_pem


PRIVATE_KEY, PUBLIC_KEY = _rsa_keypair()


def _admin_headers() -> dict[str, str]:
    now = int(time.time())
    payload = {
        "sub": str(ADMIN_SUB),
        "email": ADMIN_EMAIL,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 3600,
    }
    return {"Authorization": f"Bearer {jwt.encode(payload, PRIVATE_KEY, algorithm='RS256')}"}


def _get(client: TestClient[Litestar], url: str) -> dict[str, Any]:
    response = client.get(url, headers=_admin_headers())
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _catalogue(
    session: Session,
    *,
    external_id: str,
    source: DiscoverySource = DiscoverySource.GOVDATA,
    pipeline_stage: str = "T0",
) -> CatalogueService:
    jurisdiction = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        name_i18n={"en": "Testland"},
        code=f"T{uuid.uuid4().hex[:8]}",
    )
    session.add(jurisdiction)
    session.flush()
    row = CatalogueService(
        source=source,
        external_id=external_id,
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        raw_payload={"id": external_id},
        pipeline_stage=pipeline_stage,
    )
    session.add(row)
    session.flush()
    return row


def _task(
    session: Session,
    *,
    catalogue: CatalogueService,
    status: DiscoveryTaskStatus,
    kind: DiscoveryTaskKind = DiscoveryTaskKind.FETCH_URL,
    lease_expires_at: datetime | None = None,
    result_note: str | None = None,
) -> DiscoveryTask:
    task = DiscoveryTask(
        catalogue_service_id=catalogue.id,
        kind=kind,
        target_url="https://example.gov/service",
        status=status,
        lease_expires_at=lease_expires_at,
        result_note=result_note,
    )
    session.add(task)
    session.flush()
    return task


def _candidate(
    session: Session, catalogue: CatalogueService, key: str, status: DiscoveryCandidateStatus
) -> DiscoveryDocumentCandidate:
    row = DiscoveryDocumentCandidate(jurisdiction_id=catalogue.jurisdiction_id, key=key, status=status)
    session.add(row)
    session.flush()
    return row


def _artifact(session: Session, catalogue: CatalogueService, kind: DiscoveryArtifactKind, sha: str, size: int) -> None:
    session.add(
        DiscoveryArtifact(
            catalogue_service_id=catalogue.id,
            kind=kind,
            storage_key=f"discovery/{catalogue.id}/{kind.value}/{sha}",
            sha256=sha,
            content_type="text/html",
            byte_size=size,
            source_url="https://example.gov/page",
            fetched_at=datetime.now(UTC),
        )
    )
    session.flush()


def _seed_coverage_fixture(session: Session) -> None:
    now = datetime.now(UTC)
    gov = _catalogue(session, external_id="agg-gov", pipeline_stage="T0")
    pvog = _catalogue(session, external_id="agg-pvog", source=DiscoverySource.PVOG, pipeline_stage="T4")
    _task(session, catalogue=gov, status=DiscoveryTaskStatus.CLAIMED, lease_expires_at=now - timedelta(minutes=1))
    _task(session, catalogue=pvog, status=DiscoveryTaskStatus.FAILED, kind=DiscoveryTaskKind.HARVEST_PAYLOAD)
    done = _task(session, catalogue=gov, status=DiscoveryTaskStatus.COMPLETED)
    session.add_all(
        [
            DiscoveryFetchLog(discovery_task_id=done.id, http_status=200),
            DiscoveryFetchLog(discovery_task_id=done.id, http_status=500),
        ]
    )
    _task(
        session,
        catalogue=gov,
        status=DiscoveryTaskStatus.COMPLETED,
        kind=DiscoveryTaskKind.LLM_EXTRACT,
        result_note="docs=3 edges=1 dropped=0",
    )
    _task(
        session,
        catalogue=gov,
        status=DiscoveryTaskStatus.COMPLETED,
        kind=DiscoveryTaskKind.LLM_EXTRACT,
        result_note="login_wall",
    )
    _artifact(session, gov, DiscoveryArtifactKind.HTML_SNAPSHOT, "a" * 64, 120)
    session.add_all(
        [
            DiscoveryRun(status="succeeded", started_at=now, finished_at=now - timedelta(hours=1), claimed_count=7),
            DiscoveryRun(status="running", started_at=now - timedelta(hours=3)),
        ]
    )
    session.flush()


def _row_counts(session: Session) -> dict[str, int]:
    return {
        model.__name__: int(session.scalar(select(func.count()).select_from(model)) or 0) for model in COUNTED_MODELS
    }


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    monkeypatch.setattr(settings, "supabase_jwks_url", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setattr(settings, "supabase_jwt_issuer", ISSUER)
    monkeypatch.setattr(settings, "discovery_admin_emails", ADMIN_EMAIL)
    verifier = JwtVerifier(key_resolver=lambda token: PUBLIC_KEY, issuer=ISSUER, audience=AUDIENCE)
    use_jwt_verifier(monkeypatch, verifier)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


def test_flow_reports_catalogue_and_candidate_totals(client: TestClient[Litestar], db_session: Session) -> None:
    staged_row = _catalogue(db_session, external_id="agg-t0", pipeline_stage="T0")
    _catalogue(db_session, external_id="agg-t3", pipeline_stage="T3")
    _candidate(db_session, staged_row, "geburtsurkunde", DiscoveryCandidateStatus.STAGED)

    body = _get(client, FLOW_URL)

    assert body["catalogue"]["total"] == 2
    assert body["catalogue"]["by_source"] == {"govdata": 2}
    assert body["catalogue"]["by_pipeline_stage"] == {"T0": 1, "T3": 1}
    assert body["candidates"]["total"] == 1
    assert body["candidates"]["staged"] == 1


def test_flow_on_empty_database_reports_zero_totals(client: TestClient[Litestar]) -> None:
    response = client.get(FLOW_URL, headers=_admin_headers())

    assert response.status_code == 200
    body = response.json()
    assert body["catalogue"] == {"total": 0, "by_source": {}, "by_pipeline_stage": {}}
    assert body["candidates"] == {"total": 0, "staged": 0, "emitted": 0, "mentions": 0, "emit_ready": 0}
    assert body["tasks"] == ZERO_TASKS
    assert body["last_successful_run"] is None


def test_flow_reports_the_seeded_coverage_counters(client: TestClient[Litestar], db_session: Session) -> None:
    _seed_coverage_fixture(db_session)
    succeeded = db_session.scalar(select(DiscoveryRun).where(DiscoveryRun.status == "succeeded"))

    flow = _get(client, FLOW_URL)

    assert flow["sources"] == {"govdata": 1, "pvog": 1}
    assert flow["tasks"] == {"total": 5, "pending": 0, "claimed": 1, "completed": 3, "failed": 1}
    assert flow["llm_outcomes"] == {"extracted": 1, "no_documents": 0, "login_wall": 1, "no_content": 0}
    assert flow["artifacts"] == {
        "by_kind": {"html_snapshot": {"count": 1, "bytes": 120}, "screenshot": {"count": 0, "bytes": 0}},
        "total_bytes": 120,
        "bytes_cap": 9_500_000_000,
    }
    assert flow["fetch_attempts_total"] == 2
    assert flow["stale_claims"] == 1
    assert flow["stale_runs"] == 1
    assert flow["failures_by_source"] == {"pvog": 1}
    assert succeeded is not None
    assert flow["last_successful_run"]["id"] == str(succeeded.id)
    assert flow["last_successful_run"]["status"] == "succeeded"
    assert flow["last_successful_run"]["claimed_count"] == 7


def test_flow_summary_writes_nothing(client: TestClient[Litestar], db_session: Session) -> None:
    _seed_coverage_fixture(db_session)
    before = _row_counts(db_session)

    body = _get(client, FLOW_URL)

    assert body["catalogue"]["total"] == 2
    assert _row_counts(db_session) == before


def test_flow_allotments_report_period_and_exhausted(client: TestClient[Litestar], db_session: Session) -> None:
    now = datetime.now(UTC)
    budgets = BudgetService(DiscoveryRepository(db_session))
    budgets.exhaust(BudgetResource.NEURONS, now)
    snapshot = {status.resource.value: status for status in budgets.snapshot(now)}

    allotments = {item["resource"]: item for item in _get(client, FLOW_URL)["allotments"]}

    assert set(allotments) == set(snapshot)
    for resource, status in snapshot.items():
        assert allotments[resource]["period"] == status.period
        assert allotments[resource]["exhausted"] is status.exhausted
    assert allotments[BudgetResource.NEURONS.value]["exhausted"] is True


def test_flow_without_budget_rows_reports_unused_allotments(client: TestClient[Litestar]) -> None:
    body = _get(client, FLOW_URL)

    assert len(body["allotments"]) == len(BudgetResource)
    for item in body["allotments"]:
        assert isinstance(item["period"], str)
        assert item["used"] == 0
        assert item["exhausted"] is False
