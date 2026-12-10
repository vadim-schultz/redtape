"""Per-procedure category codes: stored per procedure and page, inherited by the procedure's candidates, and vetted."""

from __future__ import annotations

import importlib.util
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.features.discovery.repositories.candidate_category_support import candidate_category_support
from app.features.taxonomy.repository import TaxonomyRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.discovery import (
    CatalogueService,
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryCandidateMention,
    DiscoveryDocumentCandidate,
    DiscoveryMentionRole,
    DiscoveryProcedureCategory,
)
from app.models.taxonomy import Category
from litestar import Litestar
from litestar.testing import TestClient
from scripts.seed_taxonomy import seed_canonical_taxonomy
from sqlalchemy import select, text
from sqlalchemy.orm import Session

import completeness_world as world
from completeness_world import Row
from discovery_support import _catalogue
from test_discovery_machine_api import _issue_key, client  # noqa: F401

STORE_URL = "/api/v1/discovery/machine/candidates/procedure-categories"
MIGRATION = Path(__file__).parents[3] / "alembic" / "versions" / "20261210_procedure_categories.py"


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


def _item(
    procedure: CatalogueService, page: DiscoveryArtifact, codes: list[str], **overrides: object
) -> dict[str, object]:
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


def test_codes_inside_the_vocabulary_are_kept(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    vocabulary: None,
) -> None:
    """Loop 3 happy · codes the vocabulary knows are all stored, and none is counted as unknown."""
    key = _issue_key(db_session)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)

    response = _post(client, key, _item(procedure, page, ["home-and-housing", "moving-house"]))

    assert response.status_code == 200
    assert response.json()["codes_recorded"] == 2
    assert response.json()["unknown_codes"] == 0
    assert _stored(db_session, procedure, page) == {"home-and-housing", "moving-house"}


def test_codes_outside_the_vocabulary_are_dropped(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    vocabulary: None,
) -> None:
    """Loop 3 negative · a code the vocabulary does not know is dropped and counted; the known code is stored."""
    key = _issue_key(db_session)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)

    response = _post(client, key, _item(procedure, page, ["home-and-housing", "not-a-code"]))

    assert response.status_code == 200
    assert response.json()["codes_recorded"] == 1
    assert response.json()["unknown_codes"] == 1
    assert _stored(db_session, procedure, page) == {"home-and-housing"}


def _page_codes(db_session: Session, procedure: CatalogueService, page: DiscoveryArtifact, codes: list[str]) -> None:
    """Store ``codes`` as the codes the ``page`` of ``procedure`` states, as the worker would."""
    db_session.add_all(
        [
            DiscoveryProcedureCategory(
                catalogue_service_id=procedure.id,
                artifact_id=page.id,
                category_code=code,
                extractor_version="1",
            )
            for code in codes
        ]
    )
    db_session.flush()


def _supports(db_session: Session, owner: DiscoveryDocumentCandidate) -> list[tuple[str, int]]:
    """Return ``(code, procedures)`` for every category the candidate's procedures give it."""
    return [(support.code, support.procedures) for support in candidate_category_support(db_session, owner.id)]


def test_pvog_candidate_inherits_its_procedure_page_codes(db_session: Session) -> None:
    """Loop 2 happy · a PVOG candidate with no codes of its own inherits the codes its procedure's page states."""
    (procedure,) = world.procedures(db_session, 1)
    page = _page(db_session, procedure)
    _page_codes(db_session, procedure, page, ["home-and-housing"])
    owner = world.candidate(db_session, procedure, "pvog-inherits")
    world.mentioned(db_session, owner, [procedure], [Row(0, None, "pvog", 0.9)])

    assert _supports(db_session, owner) == [("home-and-housing", 1)]


def test_candidate_of_an_unextracted_procedure_inherits_nothing(db_session: Session) -> None:
    """Loop 2 negative · the candidate gets the code of its extracted procedure once; its unextracted one adds none."""
    extracted, unextracted = world.procedures(db_session, 2)
    page = _page(db_session, extracted)
    _page_codes(db_session, extracted, page, ["home-and-housing"])
    owner = world.candidate(db_session, extracted, "pvog-mixed")
    world.mentioned(
        db_session,
        owner,
        [extracted, unextracted],
        [Row(0, None, "pvog", 0.9), Row(1, None, "pvog", 0.9)],
    )

    assert _supports(db_session, owner) == [("home-and-housing", 1)]


def _backfill_sql() -> str:
    """Load the migration module by its path and return the SQL of its data step."""
    spec = importlib.util.spec_from_file_location("procedure_categories_migration", MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.BACKFILL_SQL


def _category(db_session: Session, code: str, *, active: bool = True, parent: Category | None = None) -> Category:
    """Add a canonical category ``code`` under ``parent``; an inactive one is kept out of the vocabulary."""
    row = Category(code=code, name_i18n={"de": code}, is_active=active, parent_id=parent.id if parent else None)
    db_session.add(row)
    db_session.flush()
    return row


def _llm_mention(
    db_session: Session,
    owner: DiscoveryDocumentCandidate,
    procedure: CatalogueService,
    page: DiscoveryArtifact | None,
    codes: list[str],
    *,
    extractor: str = "llm",
) -> None:
    """Add one mention of ``owner`` in ``procedure`` on ``page`` that states ``codes``."""
    db_session.add(
        DiscoveryCandidateMention(
            candidate_id=owner.id,
            catalogue_service_id=procedure.id,
            artifact_id=page.id if page else None,
            role=DiscoveryMentionRole.REQUIRED,
            excerpt="Bitte mitbringen",
            source_field=f"details[{uuid.uuid4().hex[:8]}]",
            extractor=extractor,
            extractor_version="7",
            category_codes=codes,
        )
    )
    db_session.flush()


def test_backfill_copies_the_active_llm_codes_of_each_page(db_session: Session) -> None:
    """Backfill happy · the LLM codes of a page that the active vocabulary knows are copied under its procedure and page."""
    housing = _category(db_session, "home-and-housing")
    _category(db_session, "moving-house", parent=housing)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)
    owner = world.candidate(db_session, procedure, "backfill-happy")
    _llm_mention(db_session, owner, procedure, page, ["home-and-housing", "moving-house"])

    db_session.execute(text(_backfill_sql()))

    assert _stored(db_session, procedure, page) == {"home-and-housing", "moving-house"}


def test_backfill_skips_codes_outside_the_vocabulary_and_non_llm_or_pageless_mentions(db_session: Session) -> None:
    """Backfill negative · inactive, orphaned and unknown codes, PVOG and manual mentions, and pageless mentions copy nothing."""
    _category(db_session, "home-and-housing")
    retired = _category(db_session, "retired-parent", active=False)
    _category(db_session, "retired-child", parent=retired)
    _category(db_session, "retired", active=False)
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)
    owner = world.candidate(db_session, procedure, "backfill-negative")
    _llm_mention(db_session, owner, procedure, page, ["retired", "retired-child", "not-a-code"])
    _llm_mention(db_session, owner, procedure, page, ["home-and-housing"], extractor="pvog")
    _llm_mention(db_session, owner, procedure, page, ["home-and-housing"], extractor="manual")
    _llm_mention(db_session, owner, procedure, None, ["home-and-housing"])

    db_session.execute(text(_backfill_sql()))

    assert _stored(db_session, procedure, page) == set()


def test_backfill_keeps_exactly_the_codes_the_taxonomy_knows(db_session: Session) -> None:
    """Backfill equivalence · the codes the data step copies are the codes the taxonomy service reports as known."""
    housing = _category(db_session, "home-and-housing")
    _category(db_session, "moving-house", parent=housing)
    retired = _category(db_session, "retired-parent", active=False)
    _category(db_session, "retired-child", parent=retired)
    codes = ["home-and-housing", "moving-house", "retired-child", "not-a-code"]
    procedure = _catalogue(db_session)
    page = _page(db_session, procedure)
    owner = world.candidate(db_session, procedure, "backfill-equivalence")
    _llm_mention(db_session, owner, procedure, page, codes)

    db_session.execute(text(_backfill_sql()))

    known = TaxonomyService(TaxonomyRepository(db_session)).known_category_codes(codes)
    assert _stored(db_session, procedure, page) == known == {"home-and-housing", "moving-house"}
