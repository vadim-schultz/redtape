"""``DOCUMENTS_SOURCE``: ``resolved`` keeps the public documents, ``registry`` serves the registry items (D3a, step 5)."""

from __future__ import annotations

import pytest
from app.config import Settings, settings
from app.models.document import Document
from app.models.resolution import DocumentOrigin
from app.shared.documents_source import DocumentsSource
from litestar import Litestar
from litestar.testing import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document

DOCUMENTS = "/api/v1/documents"


def _registry_item(db_session: Session, scene: Scene, slug: str) -> Document:
    """Persist a registry item in the scene's jurisdiction, with no member and no category."""
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug},
        origin=DocumentOrigin.REGISTRY,
        item_kind="document",
    )
    db_session.add(document)
    db_session.flush()
    return document


def _suggestion(db_session: Session, scene: Scene, slug: str) -> Document:
    """Persist a suggestion document in the scene's jurisdiction, which the resolved list shows."""
    document = Document(
        jurisdiction_id=scene.jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug},
        origin=DocumentOrigin.SUGGESTION,
    )
    db_session.add(document)
    db_session.flush()
    return document


def test_registry_source_lists_and_serves_registry_items_only(
    client: TestClient[Litestar], db_session: Session, scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under ``registry`` the list holds the registry items only, and a registry item has a detail."""
    resolved = resolved_document(db_session, scene, "resolved-listed")
    item = _registry_item(db_session, scene, "registry-listed")
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.REGISTRY)

    listing = client.get(DOCUMENTS)
    detail = client.get(f"{DOCUMENTS}/{item.id}")

    assert listing.status_code == 200
    assert [card["id"] for card in listing.json()["items"]] == [str(item.id)]
    assert listing.json()["total"] == 1
    assert detail.status_code == 200
    assert resolved.id not in [card["id"] for card in listing.json()["items"]]


def test_registry_source_answers_404_for_a_resolved_document(
    client: TestClient[Litestar], db_session: Session, scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under ``registry`` a resolved document answers 404 on detail, members and related, and so does a tombstone
    whose survivor is not a registry item."""
    resolved = resolved_document(db_session, scene, "resolved-hidden")
    survivor = resolved_document(db_session, scene, "resolved-survivor")
    tombstone = resolved_document(db_session, scene, "resolved-tombstone", merged_into=survivor)
    monkeypatch.setattr(settings, "documents_source", DocumentsSource.REGISTRY)

    for path in (
        f"{DOCUMENTS}/{resolved.id}",
        f"{DOCUMENTS}/{resolved.id}/members",
        f"{DOCUMENTS}/{resolved.id}/related",
    ):
        assert client.get(path).status_code == 404, path
    tomb = client.get(f"{DOCUMENTS}/{tombstone.id}", follow_redirects=False)
    assert tomb.status_code == 404
    assert "location" not in tomb.headers


def test_resolved_source_keeps_the_list_unchanged(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """With the default ``resolved`` source a suggestion is listed and a registry item is not."""
    suggestion = _suggestion(db_session, scene, "suggestion-listed")
    item = _registry_item(db_session, scene, "registry-unlisted")

    listing = client.get(DOCUMENTS)

    listed = [card["id"] for card in listing.json()["items"]]
    assert str(suggestion.id) in listed
    assert str(item.id) not in listed
    assert client.get(f"{DOCUMENTS}/{item.id}").status_code == 404


def test_an_unknown_documents_source_is_rejected() -> None:
    """A value other than ``resolved`` or ``registry`` fails when the settings load."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, documents_source="everything")  # type: ignore[arg-type]


def test_documents_source_defaults_to_resolved() -> None:
    """Without the variable the public documents keep the resolved source."""
    assert Settings(_env_file=None).documents_source is DocumentsSource.RESOLVED
