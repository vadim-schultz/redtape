"""Fixtures of the item page tests: a public document client and the country and state rows of a scene."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.config import settings
from app.main import create_app
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.shared.documents_source import DocumentsSource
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
