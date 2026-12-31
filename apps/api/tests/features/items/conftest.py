"""Fixtures of the item page tests: a public document client, a machine client and the country and state rows of a scene."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.main import create_app
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.shared.documents_source import DocumentsSource
from app.shared.object_store import InMemoryObjectStore
from app.shared.object_store import provider as object_store_provider
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Return a public document client over the test session, with the taxonomy the cards read."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def machine_client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Return one client over the test session for the machine routes and the public documents routes."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.REGISTRY)
    store = InMemoryObjectStore()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: store)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def machine_key(db_session: Session) -> str:
    """Return a machine API key that the test session can verify."""
    keys = ApiKeyService(ApiKeyRepository(db_session))
    issued = keys.issue("discovery-ingest")
    keys.verify(issued)
    db_session.flush()
    return issued


@pytest.fixture
def registry_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve the item registry on the public documents routes, as a deploy does after L3."""
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.REGISTRY)


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    """Return the country row DE that registry items and federal services are filed under."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Deutschland"}, code="DE")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def state_09(db_session: Session) -> Jurisdiction:
    """Return the state row 09 that a state service is filed under."""
    row = Jurisdiction(kind=JurisdictionKind.REGION, name_i18n={"de": "Bayern"}, code="09")
    db_session.add(row)
    db_session.flush()
    return row
