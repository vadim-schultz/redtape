"""Entries and life-situation paths on the catalogue batch upsert: stored with the row, and kept by the decisions (D1, step 5)."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import app.features.auth.controllers.guard_session as guard_session_module
import pytest
from app.config import settings
from app.features.auth.repository import ApiKeyRepository
from app.features.auth.services.api_keys import ApiKeyService
from app.main import create_app
from app.models.discovery import CatalogueService
from app.models.document import Document
from app.models.items import EntryDecision, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from app.shared.object_store import InMemoryObjectStore
from app.shared.object_store import provider as object_store_provider
from httpx import Response
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

BATCH_URL = "/api/v1/discovery/machine/catalogue/batch"
EXTERNAL_ID = "pvog:leika:99115005104000"
PATH = {"parent_code": "99115", "leaf_code": "99115005"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entry(text: str, *, kind: str = "requirement", url: str | None = None) -> dict[str, object]:
    return {"entry_kind": kind, "text": text, "condition": None, "url": url}


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Return a client over the test session and a fresh in-memory object store."""
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
    store = InMemoryObjectStore()
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: store)
    monkeypatch.setattr(guard_session_module, "SessionLocal", lambda: _keep_open(db_session))
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def key(db_session: Session) -> str:
    """Return a machine API key that the test session can verify."""
    service = ApiKeyService(ApiKeyRepository(db_session))
    issued = service.issue("discovery-ingest")
    service.verify(issued)
    db_session.flush()
    return issued


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    """Return a country jurisdiction with a unique code."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"de": "Testland"}, code=f"E{uuid.uuid4().hex[:6]}")
    db_session.add(row)
    db_session.flush()
    return row


def _batch_item(country: Jurisdiction, **overrides: object) -> dict[str, object]:
    """Return one PVOG catalogue row of a batch, with the given overrides."""
    body: dict[str, object] = {
        "source": "pvog",
        "external_id": EXTERNAL_ID,
        "jurisdiction_id": str(country.id),
        "title_i18n": {"de": "Wohnsitz anmelden"},
        "portal_url": "https://pvog.example.de/leistung/1",
        "raw_payload": {"lebenslage": "99115005"},
    }
    body.update(overrides)
    return body


def _post(client: TestClient[Litestar], key: str, item: dict[str, object]) -> Response:
    """Post one row in a batch with the machine key."""
    return client.post(BATCH_URL, json={"items": [item]}, headers={"X-API-Key": key})


def _service(db_session: Session) -> CatalogueService:
    """Return the one PVOG catalogue row of the test."""
    return db_session.scalars(select(CatalogueService).where(CatalogueService.external_id == EXTERNAL_ID)).one()


def _entry_rows(db_session: Session, service: CatalogueService) -> list[ServiceRequirement]:
    """Return the entries of ``service`` in list order."""
    stmt = (
        select(ServiceRequirement)
        .where(ServiceRequirement.catalogue_service_id == service.id)
        .order_by(ServiceRequirement.position)
    )
    return list(db_session.scalars(stmt))


def test_batch_upsert_stores_the_entries_and_paths_with_the_row(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Happy path: the entries get their list position and their text hash, and the paths go to the row."""
    item = _batch_item(
        country,
        entries=[_entry("Personalausweis"), _entry("Geburtsurkunde", kind="form", url="https://x.example/form")],
        source_paths=[PATH],
    )

    assert _post(client, key, item).status_code == 201

    service = _service(db_session)
    rows = _entry_rows(db_session, service)
    assert [(r.position, r.entry_kind, r.text, r.url, r.text_sha256) for r in rows] == [
        (0, "requirement", "Personalausweis", None, _sha("Personalausweis")),
        (1, "form", "Geburtsurkunde", "https://x.example/form", _sha("Geburtsurkunde")),
    ]
    assert service.pvog_paths == [PATH]


def test_replacing_the_entries_keeps_the_link_decisions(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Happy path: a changed entry list replaces the entry rows, and no decision or link is deleted (I10)."""
    assert _post(client, key, _batch_item(country, entries=[_entry("Personalausweis")])).status_code == 201
    registry_item = Document(
        jurisdiction_id=country.id,
        slug=f"item-personalausweis-{uuid.uuid4().hex[:8]}",
        title_i18n={"de": "Personalausweis"},
        origin=DocumentOrigin.REGISTRY,
        item_kind="document",
    )
    db_session.add(registry_item)
    db_session.flush()
    text_hash = _sha("Personalausweis")
    db_session.add(
        EntryDecision(
            text_sha256=text_hash,
            linker_version="probe-1",
            candidates_sha256=_sha("candidates"),
            outcome="decided",
            attempts=1,
        )
    )
    db_session.flush()
    db_session.add(
        EntryLink(
            text_sha256=text_hash, document_id=registry_item.id, finder_model="finder", confirmer_model="confirmer"
        )
    )
    db_session.flush()

    changed = [_entry("Reisepass"), _entry("Personalausweis")]
    assert _post(client, key, _batch_item(country, entries=changed)).status_code == 201

    assert [r.text for r in _entry_rows(db_session, _service(db_session))] == ["Reisepass", "Personalausweis"]
    assert db_session.get(EntryDecision, text_hash) is not None
    assert db_session.get(EntryLink, (text_hash, registry_item.id)) is not None


def test_a_second_identical_upsert_writes_no_entry_row(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Negative path: a repeat with the same entries keeps the entry rows, with the same ids."""
    item = _batch_item(country, entries=[_entry("Personalausweis"), _entry("Reisepass")])
    assert _post(client, key, item).status_code == 201
    before = [row.id for row in _entry_rows(db_session, _service(db_session))]

    assert _post(client, key, item).status_code == 201

    after = [row.id for row in _entry_rows(db_session, _service(db_session))]
    assert len(before) == 2
    assert after == before


def test_an_upsert_without_entries_keeps_the_stored_ones(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Negative path: a row sent without entries or paths (null) keeps the stored entries and paths."""
    assert (
        _post(client, key, _batch_item(country, entries=[_entry("Personalausweis")], source_paths=[PATH])).status_code
        == 201
    )
    assert len(_entry_rows(db_session, _service(db_session))) == 1

    assert _post(client, key, _batch_item(country)).status_code == 201

    service = _service(db_session)
    assert [r.text for r in _entry_rows(db_session, service)] == ["Personalausweis"]
    assert service.pvog_paths == [PATH]


def test_an_upsert_with_a_bad_entry_answers_422_and_stores_nothing(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Negative path: an entry with an empty text answers 422, and the row and its entries are not stored."""
    response = _post(client, key, _batch_item(country, entries=[_entry("")]))

    assert response.status_code == 422
    assert (
        db_session.scalar(
            select(func.count()).select_from(CatalogueService).where(CatalogueService.external_id == EXTERNAL_ID)
        )
        == 0
    )
    assert db_session.scalar(select(func.count()).select_from(ServiceRequirement)) == 0
