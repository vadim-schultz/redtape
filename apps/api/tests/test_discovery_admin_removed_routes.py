"""The discovery admin routes that C6 removes answer 404; the flow route keeps answering for an admin."""

from __future__ import annotations

import pytest
from app.models.discovery import CatalogueService, DiscoveryCandidateStatus, DiscoveryDocumentCandidate
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from test_discovery_flow_route import FLOW_URL, _admin_headers, _catalogue
from test_discovery_flow_route import client as client  # noqa: F401

REMOVED_ROUTES = [
    "/api/v1/discovery/admin/tasks",
    "/api/v1/discovery/admin/catalogue",
    "/api/v1/discovery/admin/coverage",
    "/api/v1/discovery/admin/catalogue/{catalogue_id}/pipeline",
    "/api/v1/discovery/admin/catalogue/{catalogue_id}/emit-preview",
    "/api/v1/discovery/admin/catalogue/{catalogue_id}/artifacts",
    "/api/v1/discovery/admin/candidates/",
    "/api/v1/discovery/admin/candidates/{candidate_id}",
    "/api/v1/discovery/admin/candidates/{candidate_id}/edges",
    "/api/v1/discovery/admin/candidates/{candidate_id}/emit-preview",
    "/api/v1/discovery/admin/candidates/{candidate_id}/artifacts",
    "/api/v1/discovery/admin/budgets/",
    "/api/v1/admin/translations/coverage",
]


def _candidate(db_session: Session, catalogue: CatalogueService) -> DiscoveryDocumentCandidate:
    row = DiscoveryDocumentCandidate(
        jurisdiction_id=catalogue.jurisdiction_id,
        key="removed-route-candidate",
        title_i18n={"de": "Antrag"},
        status=DiscoveryCandidateStatus.STAGED,
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.mark.parametrize("template", REMOVED_ROUTES)
def test_each_removed_admin_route_answers_404(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    template: str,
) -> None:
    catalogue = _catalogue(db_session)
    candidate = _candidate(db_session, catalogue)
    path = template.format(catalogue_id=catalogue.id, candidate_id=candidate.id)

    response = client.get(path, headers=_admin_headers())

    assert response.status_code == 404


def test_the_flow_route_still_answers_200_for_an_admin(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
) -> None:
    _catalogue(db_session)

    response = client.get(FLOW_URL, headers=_admin_headers())

    assert response.status_code == 200
