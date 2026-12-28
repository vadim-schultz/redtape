"""Fixtures of the document detail, member and redirect tests: a public client and one scene per test."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.main import create_app
from app.shared.object_store import InMemoryObjectStore
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from search_support import search_store


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """A client with no auth patches: the document endpoints are public."""
    seed_canonical_taxonomy(db_session)
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def bundle_store(monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:
    """Serve the shared search store to the document and candidate routes; the scene writes its bundles there."""
    store = search_store()
    monkeypatch.setattr("app.features.documents.dependencies.get_object_store", lambda *_args, **_kwargs: store)
    monkeypatch.setattr("app.features.discovery.dependencies.get_object_store", lambda *_args, **_kwargs: store)
    return store


@pytest.fixture
def scene(db_session: Session, bundle_store: InMemoryObjectStore) -> Scene:
    """One jurisdiction with the candidates and edges of a test, their bundles in ``bundle_store``."""
    return Scene(db_session, bundle_store)
