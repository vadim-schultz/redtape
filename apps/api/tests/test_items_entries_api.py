"""``GET /entries`` of the item registry: each distinct entry text once, with its decision (D2, step 1)."""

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
from app.models.discovery import CatalogueService, DiscoverySource
from app.models.document import Document
from app.models.items import EntryDecision, EntryLink, ServiceRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

ENTRIES_URL = "/api/v1/discovery/machine/items/entries"
APPROVED = "link-0123456789ab"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@contextmanager
def _keep_open(session: Session) -> Iterator[Session]:
    """Yield ``session`` and leave it open, as the guard session scope does for the test transaction."""
    yield session


@pytest.fixture
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient[Litestar]]:
    """Return a client over the test session, with the machine routes switched on."""
    monkeypatch.setattr(settings, "discovery_machine_opt_in", True)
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


def _service(db_session: Session, country: Jurisdiction, texts: list[str], external_id: str) -> CatalogueService:
    """Store one catalogue row whose entries are ``texts`` in list order."""
    row = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=external_id,
        jurisdiction_id=country.id,
        title_i18n={"de": "Testdienst"},
        pipeline_stage="T0",
    )
    db_session.add(row)
    db_session.flush()
    for position, text in enumerate(texts):
        db_session.add(
            ServiceRequirement(
                catalogue_service_id=row.id,
                position=position,
                entry_kind="requirement",
                text=text,
                text_sha256=_sha(text),
            )
        )
    db_session.flush()
    return row


def _decide(db_session: Session, country: Jurisdiction, text: str) -> Document:
    """Store a decided link of ``text`` to one registry document and return that document."""
    item = Document(
        jurisdiction_id=country.id,
        slug=f"item-{uuid.uuid4().hex[:12]}",
        title_i18n={"de": "Personalausweis"},
        origin=DocumentOrigin.REGISTRY,
        item_kind="document",
    )
    db_session.add(item)
    db_session.flush()
    db_session.add(
        EntryDecision(
            text_sha256=_sha(text),
            linker_version=APPROVED,
            candidates_sha256=_sha("candidates"),
            outcome="decided",
            attempts=1,
        )
    )
    db_session.flush()
    db_session.add(EntryLink(text_sha256=_sha(text), document_id=item.id, finder_model="f", confirmer_model="c"))
    db_session.flush()
    return item


def _sorted_by_hash(texts: list[str]) -> list[str]:
    """Return ``texts`` in the order the listing uses: by the SHA-256 of each text."""
    return sorted(texts, key=_sha)


def test_entries_lists_each_distinct_text_once_with_its_decision(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path: a text held by two services is listed once with its count and its decision, in hash order."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    _service(db_session, country, ["Personalausweis", "Geburtsurkunde"], "pvog:leika:1")
    _service(db_session, country, ["Personalausweis"], "pvog:leika:2")
    _decide(db_session, country, "Personalausweis")
    texts = ["Personalausweis", "Geburtsurkunde"]
    first_hash = _sha(_sorted_by_hash(texts)[0])

    first = client.get(ENTRIES_URL, params={"limit": 1}, headers={"X-API-Key": key})
    second = client.get(ENTRIES_URL, params={"limit": 1, "cursor": first_hash}, headers={"X-API-Key": key})

    assert first.status_code == 200
    assert first.json()["approved_linker_version"] == APPROVED
    assert first.json()["next_cursor"] == first_hash
    rows = first.json()["entries"] + second.json()["entries"]
    assert [row["text_sha256"] for row in rows] == [_sha(text) for text in _sorted_by_hash(texts)]
    by_text = {row["text"]: row for row in rows}
    assert by_text["Personalausweis"]["service_count"] == 2
    assert by_text["Personalausweis"]["decision"] == {
        "linker_version": APPROVED,
        "candidates_sha256": _sha("candidates"),
        "outcome": "decided",
        "attempts": 1,
        "link_count": 1,
    }
    assert by_text["Geburtsurkunde"]["service_count"] == 1
    assert by_text["Geburtsurkunde"]["decision"] is None


def test_entries_refuses_a_missing_machine_key_and_a_bad_limit(
    client: TestClient[Litestar], db_session: Session, key: str, country: Jurisdiction
) -> None:
    """Negative path: no machine key answers 401, and a limit outside 1 to 1000 answers 422, not a page."""
    _service(db_session, country, ["Personalausweis"], "pvog:leika:3")

    missing_key = client.get(ENTRIES_URL)
    no_rows = client.get(ENTRIES_URL, params={"limit": 0}, headers={"X-API-Key": key})
    too_many = client.get(ENTRIES_URL, params={"limit": 1001}, headers={"X-API-Key": key})

    assert missing_key.status_code == 401
    assert no_rows.status_code == 422
    assert too_many.status_code == 422
