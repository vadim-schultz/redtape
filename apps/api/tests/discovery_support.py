"""Shared discovery test helpers: the admin JWT session, catalogue rows, tasks, candidates and artifacts."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import app.features.auth.controllers.guard_session as guard_session_module
import jwt
import pytest
from app.config import settings
from app.features.auth.adapters.jwt import JwtVerifier
from app.main import create_app
from app.models.discovery import (
    CatalogueService,
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryCandidateMention,
    DiscoveryCandidateStatus,
    DiscoveryDocumentCandidate,
    DiscoveryMentionRole,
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
from sqlalchemy.orm import Session

from auth_support import use_jwt_verifier
from excerpt_bundle_support import remember_text

ISSUER = "https://example.supabase.co/auth/v1"


AUDIENCE = "authenticated"


ADMIN_EMAIL = "discovery-admin@example.com"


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


def _token(*, sub: uuid.UUID, email: str) -> str:
    now = int(time.time())
    payload = {
        "sub": str(sub),
        "email": email,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 3600,
    }
    return jwt.encode(payload, PRIVATE_KEY, algorithm="RS256")


def _jurisdiction(session: Session) -> Jurisdiction:
    country = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        name_i18n={"en": "Testland"},
        code=f"T{uuid.uuid4().hex[:8]}",
    )
    session.add(country)
    session.flush()
    return country


def _catalogue(
    session: Session,
    *,
    source: DiscoverySource = DiscoverySource.GOVDATA,
    external_id: str = "svc-1",
) -> CatalogueService:
    jurisdiction = _jurisdiction(session)
    row = CatalogueService(
        source=source,
        external_id=external_id,
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        pipeline_stage="T0",
    )
    session.add(row)
    session.flush()
    return row


OPENED_SESSIONS: list[Session] = []


CLOSED_SESSIONS: list[Session] = []


@contextmanager
def _closing(db_session: Session) -> Iterator[Session]:
    """Mimic real SessionLocal(): a separate session on the test connection, closed on exit."""

    session = Session(bind=db_session.get_bind(), autoflush=False, join_transaction_mode="create_savepoint")
    OPENED_SESSIONS.append(session)
    try:
        yield session
    finally:
        session.close()
        CLOSED_SESSIONS.append(session)


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    OPENED_SESSIONS.clear()
    CLOSED_SESSIONS.clear()
    monkeypatch.setattr(settings, "supabase_jwks_url", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setattr(settings, "supabase_jwt_issuer", ISSUER)
    monkeypatch.setattr(settings, "discovery_admin_emails", ADMIN_EMAIL)
    verifier = JwtVerifier(key_resolver=lambda token: PUBLIC_KEY, issuer=ISSUER, audience=AUDIENCE)
    use_jwt_verifier(monkeypatch, verifier)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _closing(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def _kind_task(
    session: Session,
    catalogue: CatalogueService,
    kind: DiscoveryTaskKind,
    **fields: object,
) -> DiscoveryTask:
    task = DiscoveryTask(
        catalogue_service_id=catalogue.id,
        kind=kind,
        target_url="https://example.gov/service",
        status=DiscoveryTaskStatus.PENDING,
        **fields,
    )
    session.add(task)
    session.flush()
    return task


ADMIN_SUB = uuid.uuid4()


def _admin_headers() -> dict[str, str]:
    """Return bearer headers for one stable admin user, so repeated calls reuse the same app_user row."""
    return {"Authorization": f"Bearer {_token(sub=ADMIN_SUB, email=ADMIN_EMAIL)}"}


def _auth(email: str = ADMIN_EMAIL) -> dict[str, str]:
    sub = uuid.uuid5(uuid.NAMESPACE_URL, email)
    return {"Authorization": f"Bearer {_token(sub=sub, email=email)}"}


def _candidate(
    db_session: Session,
    catalogue: CatalogueService,
    *,
    key: str,
    status: DiscoveryCandidateStatus = DiscoveryCandidateStatus.STAGED,
    title_i18n: dict[str, str] | None = None,
) -> DiscoveryDocumentCandidate:
    row = DiscoveryDocumentCandidate(
        jurisdiction_id=catalogue.jurisdiction_id,
        key=key,
        title_i18n=title_i18n or {"de": key.title()},
        status=status,
    )
    db_session.add(row)
    db_session.flush()
    return row


def _mention(
    db_session: Session,
    candidate: DiscoveryDocumentCandidate,
    catalogue: CatalogueService,
    field: str = "details[0]",
    role: DiscoveryMentionRole = DiscoveryMentionRole.REQUIRED,
    artifact: DiscoveryArtifact | None = None,
) -> DiscoveryCandidateMention:
    row = DiscoveryCandidateMention(
        candidate_id=candidate.id,
        artifact_id=artifact.id if artifact else None,
        catalogue_service_id=catalogue.id,
        role=role,
        source_field=field,
        extractor="pvog_payload",
        extractor_version="1",
    )
    db_session.add(row)
    db_session.flush()
    remember_text(row.id, "Bitte mitbringen")
    return row


def _artifact(
    db_session: Session,
    catalogue: CatalogueService,
    kind: DiscoveryArtifactKind = DiscoveryArtifactKind.HTML_SNAPSHOT,
    *,
    fetched_at: datetime | None = None,
) -> DiscoveryArtifact:
    sha = uuid.uuid4().hex + uuid.uuid4().hex
    row = DiscoveryArtifact(
        catalogue_service_id=catalogue.id,
        kind=kind,
        storage_key=f"discovery/{catalogue.id}/{kind.value}/{sha}",
        sha256=sha,
        content_type="text/html" if kind is DiscoveryArtifactKind.HTML_SNAPSHOT else "image/png",
        byte_size=10,
        source_url="https://example.gov/page",
        fetched_at=fetched_at or datetime(2026, 10, 26, 12, 0, tzinfo=UTC),
    )
    db_session.add(row)
    db_session.flush()
    return row
