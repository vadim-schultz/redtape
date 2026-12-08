"""Machine routes of the resolution queue: the machine key gates every route, and a claim returns the packet."""

from __future__ import annotations

from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_machine_api import _issue_key, client  # noqa: F401
from features.resolution.controllers.support import ambiguous_candidate, make_queue, task_for
from features.resolution.repositories.support import EMBEDDING_MODEL, TEXT_HASH
from app.models.search import WorkTaskStatus

BASE = "/api/v1/discovery/machine/resolution"


def test_missing_machine_key_is_forbidden(client: TestClient[Litestar], db_session: Session) -> None:  # noqa: F811
    """Negative path: a claim with a non-machine credential is forbidden, and it leases no task."""
    candidate, _ = ambiguous_candidate(db_session)
    make_queue(db_session).enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)

    forbidden = client.post(f"{BASE}/claim", json={"limit": 5}, headers={"Authorization": "Bearer not-a-machine"})
    unauthenticated = client.post(f"{BASE}/claim", json={"limit": 5})

    assert (forbidden.status_code, unauthenticated.status_code) == (403, 401)
    assert task_for(db_session, candidate.id).status == WorkTaskStatus.PENDING


def test_claim_over_http_returns_the_packet(client: TestClient[Litestar], db_session: Session) -> None:  # noqa: F811
    """Happy path: a claim with a machine key returns the ambiguous candidate as one packet."""
    candidate, documents = ambiguous_candidate(db_session)
    make_queue(db_session).enqueue(candidate.id, EMBEDDING_MODEL, TEXT_HASH)

    response = client.post(f"{BASE}/claim", json={"limit": 5}, headers={"X-API-Key": _issue_key(db_session)})

    assert response.status_code == 200
    (item,) = response.json()["items"]
    assert item["candidate_id"] == str(candidate.id)
    assert [entry["document_id"] for entry in item["documents"]] == [str(d.id) for d in documents[:5]]
