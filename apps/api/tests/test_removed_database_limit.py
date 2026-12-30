"""The machine write routes hold no database size limit (N2, loop A)."""

from __future__ import annotations

import pytest
from app.config import settings
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from embedding_support import MODEL, queued
from test_discovery_machine_api import _issue_key
from translation_support import queued_task

EMBEDDINGS = "/api/v1/discovery/machine/embeddings"
TRANSLATIONS = "/api/v1/discovery/machine/translations"
pytestmark = pytest.mark.usefixtures("search_route_store")


@pytest.fixture
def former_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the former database soft limit to one byte, so any real database is above it."""
    monkeypatch.setitem(settings.__dict__, "db_soft_limit_bytes", 1)


def test_a_machine_write_succeeds_above_the_former_database_limit(
    client: TestClient[Litestar], db_session: Session, former_limit: None
) -> None:
    """Happy path: with the limit at one byte, both claim routes still answer 200."""
    queued(db_session)
    queued_task(db_session)
    headers = {"X-API-Key": _issue_key(db_session)}

    embedding = client.post(f"{EMBEDDINGS}/claim", json={"limit": 5, "model": MODEL}, headers=headers)
    translation = client.post(f"{TRANSLATIONS}/claim", json={"limit": 1}, headers=headers)

    assert (embedding.status_code, translation.status_code) == (200, 200)


def test_an_invalid_write_above_the_former_limit_answers_422_not_507(
    client: TestClient[Litestar], db_session: Session, former_limit: None
) -> None:
    """Negative path: an out-of-range limit is refused by validation (422), not by the removed guard (507)."""
    headers = {"X-API-Key": _issue_key(db_session)}

    embedding = client.post(f"{EMBEDDINGS}/claim", json={"limit": 0, "model": MODEL}, headers=headers)
    translation = client.post(f"{TRANSLATIONS}/claim", json={"limit": 0}, headers=headers)

    assert (embedding.status_code, translation.status_code) == (422, 422)
