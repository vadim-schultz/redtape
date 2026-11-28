"""Legacy and canonical list parameters on the discovery list routes, pinned before the query refactor (chapter B5)."""

from __future__ import annotations

from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_candidate_sources_api import SOURCES_URL
from test_discovery_machine_api import _issue_key
from test_discovery_machine_api import client as machine_client  # noqa: F401

MACHINE_CANDIDATES_URL = "/api/v1/discovery/machine/candidates"


def test_candidate_sources_rejects_more_than_twenty_service_ids(
    machine_client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    ids = [f"00000000-0000-0000-0000-{n:012d}" for n in range(21)]

    response = machine_client.get(SOURCES_URL, params={"catalogue_service_id": ids}, headers={"X-API-Key": key})

    assert response.status_code == 422


def test_machine_candidate_list_rejects_negative_min_mentions(
    machine_client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
) -> None:
    key = _issue_key(db_session)

    response = machine_client.get(MACHINE_CANDIDATES_URL, params={"min_mentions": -1}, headers={"X-API-Key": key})

    assert response.status_code == 422
