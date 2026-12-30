"""A set pointer whose blob is gone answers 503 with no key in the body, and logs the key (S14, D-43)."""

from __future__ import annotations

import logging
import uuid

import pytest
from app.features.documents.services.promotion import store_description_texts
from app.models.document import Document
from app.shared.object_store.http import MISSING_BLOB_DETAIL
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy.orm import Session

from candidates_public_world import Scene
from features.documents.support import resolved_document
from search_support import search_store

DOCUMENTS = "/api/v1/documents"


def _described(session: Session, scene: Scene) -> str:
    """Return the id of a document whose description sits in the shared store, behind its pointer."""
    document = resolved_document(session, scene, "personalausweis")
    store_description_texts(search_store(), document, {"de": "Beschreibung"})
    session.flush()
    return str(document.id)


def test_detail_serves_its_description_while_the_blob_is_there(
    client: TestClient[Litestar], db_session: Session, scene: Scene
) -> None:
    """Happy path: with the blob in the store, the detail answers 200 and serves the description."""
    document_id = _described(db_session, scene)

    response = client.get(f"{DOCUMENTS}/{document_id}", headers={"Accept-Language": "de"})

    assert response.status_code == 200
    assert response.json()["description"] == "Beschreibung"


def test_detail_with_a_missing_blob_answers_503_without_the_key_and_logs_it(
    client: TestClient[Litestar], db_session: Session, scene: Scene, caplog: pytest.LogCaptureFixture
) -> None:
    """Negative path: a missing blob answers 503 with the generic body; the key appears only in the log."""
    document_id = _described(db_session, scene)
    document = db_session.get(Document, uuid.UUID(document_id))
    assert document is not None and document.description_storage_key is not None
    key = document.description_storage_key
    search_store().delete(key)

    with caplog.at_level(logging.ERROR, logger="app.shared.object_store.http"):
        response = client.get(f"{DOCUMENTS}/{document_id}", headers={"Accept-Language": "de"})

    assert response.status_code == 503
    assert response.json()["detail"] == MISSING_BLOB_DETAIL
    assert key not in response.text
    assert any(key in record.getMessage() for record in caplog.records)
