"""A promotion through the vote route puts its description blob through the object store (S7, decision 3)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from app.main import create_app
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.suggestion_vote import SuggestionVote
from app.models.user import AppUser
from app.shared.object_store import InMemoryObjectStore, ObjectStore
from app.shared.object_store import provider as object_store_provider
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
    """Serve ``store`` through the object store provider; ``None`` models no storage."""
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: store)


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


def test_promotion_put_through_the_vote_route_stores_the_description_blob(
    client: TestClient[Litestar],
    db_session: Session,
    jurisdiction: Jurisdiction,
    submitter: AppUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path: the approving vote promotes the suggestion and its description put reaches the store."""
    store = InMemoryObjectStore()
    _serve(monkeypatch, store)

    response = _approving_vote(client, db_session, jurisdiction, submitter)

    assert response.status_code == 200
    assert _documents(db_session, jurisdiction) == 1
    assert len(store.stored_keys()) == 1


def test_promotion_without_a_store_creates_no_document(
    client: TestClient[Litestar],
    db_session: Session,
    jurisdiction: Jurisdiction,
    submitter: AppUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path: with no store configured, the approving vote answers 503 and creates no document."""
    _serve(monkeypatch, None)

    response = _approving_vote(client, db_session, jurisdiction, submitter)

    assert response.status_code == 503
    assert _documents(db_session, jurisdiction) == 0
