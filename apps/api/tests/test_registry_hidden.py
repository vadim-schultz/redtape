"""Registry items stay off the public routes until D3a relaxes the rule under DOCUMENTS_SOURCE (D1, step 2)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from app.main import create_app
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import DocumentOrigin
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

URL = "/api/v1/documents"


def _document(session: Session, jurisdiction_id: uuid.UUID, slug: str, origin: DocumentOrigin) -> Document:
    """Add one document of ``origin`` with a German title that equals its slug."""
    row = Document(jurisdiction_id=jurisdiction_id, slug=slug, title_i18n={"de": slug}, origin=origin)
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    """Return the country that the test documents are filed under."""
    row = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        code=f"R{uuid.uuid4().hex[:6]}",
        administrative_roles=["COUNTRY"],
        name_i18n={"de": "Testland"},
        multiple_postal_codes=False,
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def client(
    db_session: Session, country: Jurisdiction, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient[Litestar]]:
    """Return a public client over the test session."""
    monkeypatch.setattr("app.main.provide_session", lambda: db_session)
    with TestClient(create_app()) as test_client:
        test_client.jurisdiction_id = str(country.id)  # type: ignore[attr-defined]
        yield test_client


def _slugs(client: TestClient[Litestar]) -> list[str]:
    """Return the slugs of the public list for the test jurisdiction."""
    response = client.get(URL, params={"jurisdiction_id": client.jurisdiction_id})  # type: ignore[attr-defined]
    assert response.status_code == 200
    return [item["slug"] for item in response.json()["items"]]


def test_list_and_detail_still_serve_a_suggestion_document(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: a suggestion document is listed and its detail answers 200, as before the registry."""
    suggestion = _document(db_session, country.id, "suggestion-doc", DocumentOrigin.SUGGESTION)

    assert "suggestion-doc" in _slugs(client)
    assert client.get(f"{URL}/{suggestion.id}").status_code == 200


def test_registry_item_is_not_served_publicly(
    client: TestClient[Litestar], db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: a registry item answers 404 on detail, related and members, and is absent from the list."""
    item = _document(db_session, country.id, "item-wohnsitz-anmelden-abcdef12", DocumentOrigin.REGISTRY)

    assert item.slug not in _slugs(client)
    assert client.get(f"{URL}/{item.id}").status_code == 404
    assert client.get(f"{URL}/{item.id}/related").status_code == 404
    assert client.get(f"{URL}/{item.id}/members").status_code == 404
