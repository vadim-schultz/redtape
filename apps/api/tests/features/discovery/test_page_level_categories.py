"""Per-procedure category codes: stored per procedure and page, inherited by the procedure's candidates, and vetted."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from app.models.discovery import (
    CatalogueService,
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryProcedureCategory,
)
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy import select
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from test_discovery_machine_api import _issue_key, client  # noqa: F401

STORE_URL = "/api/v1/discovery/machine/candidates/procedure-categories"


@pytest.fixture
def vocabulary(db_session: Session) -> None:
    """Seed the canonical category vocabulary the store step checks codes against."""
    seed_canonical_taxonomy(db_session)


def _page(db_session: Session, procedure: CatalogueService) -> DiscoveryArtifact:
    """Add a captured page of ``procedure`` and return it."""
    sha = uuid.uuid4().hex * 2
    artifact = DiscoveryArtifact(
        catalogue_service_id=procedure.id,
        kind=DiscoveryArtifactKind.HTML_SNAPSHOT,
        storage_key=f"discovery/{procedure.id}/html_snapshot/{sha}",
        sha256=sha,
        content_type="text/html",
        byte_size=10,
        source_url="https://example.gov/page",
        fetched_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
    )
    db_session.add(artifact)
    db_session.flush()
    return artifact


def _item(procedure: CatalogueService, page: DiscoveryArtifact, codes: list[str], **overrides: object) -> dict[str, object]:
    """Return one store item for ``page`` of ``procedure`` carrying ``codes``."""
    body: dict[str, object] = {
        "catalogue_service_id": str(procedure.id),
        "artifact_id": str(page.id),
        "category_codes": codes,
        "extractor_version": "1",
    }
    body.update(overrides)
    return body


def _post(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    """Post ``items`` to the procedure category route with the machine key."""
    return client.post(STORE_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _stored(db_session: Session, procedure: CatalogueService, page: DiscoveryArtifact) -> set[str]:
    """Return the category codes stored for ``page`` of ``procedure``."""
    db_session.expire_all()
    rows = db_session.scalars(
        select(DiscoveryProcedureCategory).where(
            DiscoveryProcedureCategory.catalogue_service_id == procedure.id,
            DiscoveryProcedureCategory.artifact_id == page.id,
        )
    )
    return {row.category_code for row in rows}


def test_procedure_codes_are_stored_per_procedure_and_page(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    vocabulary: None,
) -> None:
    """Loop 1 happy · the codes of a procedure page are stored under its procedure and that page."""
    key = _issue_key(db_session)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)

    response = _post(client, key, _item(procedure, page, ["home-and-housing", "moving-house"]))

    assert response.status_code == 200
    assert response.json()["procedures_recorded"] == 1
    assert _stored(db_session, procedure, page) == {"home-and-housing", "moving-house"}


def test_unknown_procedure_rejects_the_batch_and_stores_nothing(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    vocabulary: None,
) -> None:
    """Loop 1 negative · a batch naming an unknown procedure is rejected whole; no code is written."""
    key = _issue_key(db_session)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)
    unknown = _item(procedure, page, ["home-and-housing"], catalogue_service_id=str(uuid.uuid4()))

    response = _post(client, key, _item(procedure, page, ["moving-house"]), unknown)

    assert response.status_code == 404
    assert response.json()["detail"] == "Catalogue service not found"
    assert _stored(db_session, procedure, page) == set()
