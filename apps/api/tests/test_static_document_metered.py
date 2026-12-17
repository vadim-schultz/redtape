"""A promotion through the vote route puts its description blob through the metered object store (S7, decision 3)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import app.features.discovery.dependencies as discovery_dependencies
import pytest
from app.features.discovery.domain.budget_resources import BudgetResource
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.budgets import BudgetService
from app.main import create_app
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.suggestion_vote import SuggestionVote
from app.models.user import AppUser
from app.shared.object_store import (
    InMemoryObjectStore,
    MeteredObjectStore,
    ObjectStore,
    ObjectStoreMeter,
    noop_meter,
)
from httpx import Response
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from test_vote_endpoints import _patch_auth, _suggestion, _token_for, _vote_url, _voters


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Serve the app over the test session, with the JWT verifier the vote tests use."""
    _patch_auth(monkeypatch)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def jurisdiction(db_session: Session) -> Jurisdiction:
    """Return a fresh jurisdiction for one test."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def submitter(db_session: Session) -> AppUser:
    """Return a fresh user who submits the suggestion."""
    row = AppUser(id=uuid.uuid4(), email=f"{uuid.uuid4().hex}@example.com")
    db_session.add(row)
    db_session.flush()
    return row


def _serve(monkeypatch: pytest.MonkeyPatch, store: ObjectStore | None) -> None:
    """Serve ``store`` through the ledger meter, the way the discovery dependencies build the metered store."""

    def metered(meter: ObjectStoreMeter = noop_meter) -> ObjectStore | None:
        return None if store is None else MeteredObjectStore(store, meter)

    monkeypatch.setattr(discovery_dependencies, "get_object_store", metered)


def _approving_vote(
    client: TestClient[Litestar], session: Session, jurisdiction: Jurisdiction, submitter: AppUser
) -> Response:
    """Vote for a new-document suggestion that already has two votes, so the third vote approves and promotes it."""
    suggestion = _suggestion(session, jurisdiction, submitter)
    voters = _voters(session, 3)
    session.add_all(SuggestionVote(suggestion_id=suggestion.id, user_id=v.id, value=1) for v in voters[:2])
    session.flush()
    headers = {"Authorization": f"Bearer {_token_for(voters[2].id)}"}
    return client.put(_vote_url(suggestion.id), json={"value": 1}, headers=headers)


def _documents(session: Session, jurisdiction: Jurisdiction) -> int:
    """Return how many documents the jurisdiction holds."""
    return int(
        session.scalar(select(func.count()).select_from(Document).where(Document.jurisdiction_id == jurisdiction.id))
        or 0
    )


def _used(session: Session) -> Decimal:
    """Return the Class A usage in the budget period containing now."""
    return BudgetService(DiscoveryRepository(session)).status(BudgetResource.R2_CLASS_A, datetime.now(UTC)).used


def test_promotion_put_through_the_vote_route_is_counted_in_the_budget(
    client: TestClient[Litestar],
    db_session: Session,
    jurisdiction: Jurisdiction,
    submitter: AppUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The approving vote promotes the suggestion, and its description put counts as one Class A operation."""
    _serve(monkeypatch, InMemoryObjectStore())

    response = _approving_vote(client, db_session, jurisdiction, submitter)

    assert response.status_code == 200
    assert _documents(db_session, jurisdiction) == 1
    assert _used(db_session) == 1


def test_promotion_without_a_store_creates_no_document_and_counts_nothing(
    client: TestClient[Litestar],
    db_session: Session,
    jurisdiction: Jurisdiction,
    submitter: AppUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With no store configured, the approving vote answers 503, creates no document and counts nothing."""
    _serve(monkeypatch, None)

    response = _approving_vote(client, db_session, jurisdiction, submitter)

    assert response.status_code == 503
    assert _documents(db_session, jurisdiction) == 0
    assert _used(db_session) == 0
