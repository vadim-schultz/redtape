"""``PUT /entries/{text_sha256}/decision``: one route stores a decision and its links, and refuses what I4 forbids (D2, step 2)."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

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
from httpx import Response
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

DECISION_URL = "/api/v1/discovery/machine/items/entries/{text_sha256}/decision"
APPROVED = "link-0123456789ab"
CANDIDATES = hashlib.sha256(b"candidates").hexdigest()
PERSONAL = "Personalausweis"
FINDER = "@cf/deepseek-ai/deepseek-v4.1-flash-1214"
CONFIRMER = "@cf/zai-org/glm-5.3"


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


@pytest.fixture
def entry_text(db_session: Session, country: Jurisdiction) -> str:
    """Store one catalogue row whose only entry is ``PERSONAL`` and return that text."""
    row = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=f"pvog:leika:{uuid.uuid4().hex[:8]}",
        jurisdiction_id=country.id,
        title_i18n={"de": "Testdienst"},
        pipeline_stage="T0",
    )
    db_session.add(row)
    db_session.flush()
    db_session.add(
        ServiceRequirement(
            catalogue_service_id=row.id, position=0, entry_kind="requirement", text=PERSONAL, text_sha256=_sha(PERSONAL)
        )
    )
    db_session.flush()
    return PERSONAL


def _registry_item(db_session: Session, country: Jurisdiction, kind: str) -> Document:
    """Store one registry item of ``kind`` under the country and return it."""
    item = Document(
        jurisdiction_id=country.id,
        slug=f"item-{uuid.uuid4().hex[:12]}",
        title_i18n={"de": "Testdokument"},
        origin=DocumentOrigin.REGISTRY,
        item_kind=kind,
    )
    db_session.add(item)
    db_session.flush()
    return item


def _link(document: Document) -> dict[str, str]:
    """Return one link of a decision body, to ``document`` with the two probe models."""
    return {"document_id": str(document.id), "finder_model": FINDER, "confirmer_model": CONFIRMER}


def _body(
    *, outcome: str = "decided", links: list[dict[str, str]] | None = None, linker: str = APPROVED, attempts: int = 1
) -> dict[str, Any]:
    """Return one decision body, decided with no links unless the test gives some."""
    return {
        "linker_version": linker,
        "candidates_sha256": CANDIDATES,
        "outcome": outcome,
        "attempts": attempts,
        "links": links or [],
    }


def _put(client: TestClient[Litestar], key: str, text: str, body: dict[str, Any]) -> Response:
    """Send one decision of ``text`` with the machine key."""
    return client.put(DECISION_URL.format(text_sha256=_sha(text)), json=body, headers={"X-API-Key": key})


def _stored_links(db_session: Session, text: str) -> set[uuid.UUID]:
    """Return the ids of the documents that ``text`` links to in the store."""
    stmt = select(EntryLink.document_id).where(EntryLink.text_sha256 == _sha(text))
    return set(db_session.scalars(stmt))


def _stored_decisions(db_session: Session, text: str) -> list[EntryDecision]:
    """Return the decision rows of ``text``; a refused request must leave none."""
    return list(db_session.scalars(select(EntryDecision).where(EntryDecision.text_sha256 == _sha(text))))


def _stored_link_rows(db_session: Session, text: str) -> list[EntryLink]:
    """Return the link rows of ``text``, one per stored link, so that a duplicate row would show."""
    return list(db_session.scalars(select(EntryLink).where(EntryLink.text_sha256 == _sha(text))))


def test_put_decision_replaces_links_and_stores_an_empty_decision(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    entry_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path: a new link set replaces the old one, and an empty decision is stored and repeats unchanged."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    first_item = _registry_item(db_session, country, "document")
    second_item = _registry_item(db_session, country, "document")

    assert _put(client, key, entry_text, _body(links=[_link(first_item)])).status_code == 200
    assert _stored_links(db_session, entry_text) == {first_item.id}
    assert _put(client, key, entry_text, _body(links=[_link(second_item)])).status_code == 200
    assert _stored_links(db_session, entry_text) == {second_item.id}

    empty = _put(client, key, entry_text, _body(links=[]))
    repeated = _put(client, key, entry_text, _body(links=[]))

    expected = {
        "linker_version": APPROVED,
        "candidates_sha256": CANDIDATES,
        "outcome": "decided",
        "attempts": 1,
        "link_count": 0,
    }
    assert empty.json() == expected
    assert repeated.json() == expected
    assert _stored_links(db_session, entry_text) == set()


def test_an_invalid_decision_keeps_the_stored_links(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    entry_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path: an invalid reply stores its decision row and leaves the links of an earlier decision in place."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    document = _registry_item(db_session, country, "document")
    assert _put(client, key, entry_text, _body(links=[_link(document)])).status_code == 200

    invalid = _put(client, key, entry_text, _body(outcome="invalid", attempts=2))

    assert invalid.status_code == 200
    assert invalid.json()["outcome"] == "invalid"
    assert invalid.json()["attempts"] == 2
    assert invalid.json()["link_count"] == 1
    assert _stored_links(db_session, entry_text) == {document.id}


def test_put_decision_refuses_without_writes(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    entry_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path: an unapproved or unset version answers 409, an unknown text 404, and a link that is not a
    registry document, or an invalid decision with links, 422. None of them writes a row."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    document = _registry_item(db_session, country, "document")
    task = _registry_item(db_session, country, "task")
    unapproved = _put(client, key, entry_text, _body(linker="link-ffffffffffff", links=[_link(document)]))
    monkeypatch.setattr(settings, "approved_linker_version", None)
    unset = _put(client, key, entry_text, _body(links=[_link(document)]))
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    unknown = client.put(
        DECISION_URL.format(text_sha256=_sha("nicht vorhanden")), json=_body(), headers={"X-API-Key": key}
    )
    task_link = _put(client, key, entry_text, _body(links=[_link(task)]))
    invalid_with_links = _put(client, key, entry_text, _body(outcome="invalid", links=[_link(document)]))

    assert unapproved.status_code == 409
    assert unset.status_code == 409
    assert unknown.status_code == 404
    assert task_link.status_code == 422
    assert invalid_with_links.status_code == 422
    assert _stored_decisions(db_session, entry_text) == []
    assert _stored_links(db_session, entry_text) == set()


def test_a_repeated_decision_with_links_stores_one_row_per_link(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    entry_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy path: the same decided body sent twice answers 200 both times and leaves one decision and one row per link."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    first_item = _registry_item(db_session, country, "document")
    second_item = _registry_item(db_session, country, "document")
    body = _body(links=[_link(first_item), _link(second_item)])

    assert _put(client, key, entry_text, body).status_code == 200
    assert _put(client, key, entry_text, body).status_code == 200

    assert len(_stored_decisions(db_session, entry_text)) == 1
    assert _stored_links(db_session, entry_text) == {first_item.id, second_item.id}
    assert len(_stored_link_rows(db_session, entry_text)) == 2


def test_a_repeat_that_links_a_task_leaves_the_first_write_in_place(
    client: TestClient[Litestar],
    db_session: Session,
    key: str,
    country: Jurisdiction,
    entry_text: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path: a repeat that links a task answers 422 and changes neither the decision nor its links."""
    monkeypatch.setattr(settings, "approved_linker_version", APPROVED)
    document = _registry_item(db_session, country, "document")
    task = _registry_item(db_session, country, "task")
    assert _put(client, key, entry_text, _body(links=[_link(document)])).status_code == 200

    repeat = _put(client, key, entry_text, _body(links=[_link(document), _link(task)]))

    assert repeat.status_code == 422
    assert len(_stored_decisions(db_session, entry_text)) == 1
    assert _stored_links(db_session, entry_text) == {document.id}
    assert len(_stored_link_rows(db_session, entry_text)) == 1
