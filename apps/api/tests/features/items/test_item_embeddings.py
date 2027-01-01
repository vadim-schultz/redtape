"""Item embeddings: hybrid search finds a registry item by meaning, and the embedding routes list, store and reject (D4b, step 2)."""

from __future__ import annotations

from typing import Any

import pytest
from app.config import settings
from app.models.document import Document
from app.models.jurisdiction import Jurisdiction
from app.models.search import EMBEDDING_DIM, DocumentEmbedding, DocumentSearchText
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.object_store import provider as object_store_provider
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from features.items.machine_support import refresh
from features.items.support import item
from query_embedder_support import FakeQueryEmbedder
from search_query_world import query_vector

SEARCH_URL = "/api/v1/documents"
DUE_URL = "/api/v1/discovery/machine/items/embeddings/due"
PUT_URL = "/api/v1/discovery/machine/items/embeddings"
OTHER_MODEL = "@cf/example/other-embedder"


class ReadOutageStore(InMemoryObjectStore):
    """A store whose every read fails as an outage of the object store does."""

    def get(self, key: str) -> bytes:
        """Raise the typed outage error without reading anything."""
        raise ObjectStoreUnavailableError("the object store is down")


@pytest.fixture
def embedder(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hybrid search on, and a query embedder that gives "reisepass" the query vector and no other text a vector."""
    monkeypatch.setattr(settings, "search_hybrid_enabled", True)
    fake = FakeQueryEmbedder(vectors={"reisepass": query_vector()})
    monkeypatch.setattr("app.features.search.dependencies.get_query_embedder", lambda: fake)


def _identity_card(session: Session, country: Jurisdiction) -> Document:
    """Return a registry item named "Personalausweis" whose text never holds "Reisepass"."""
    row = item(session, country, "Personalausweis")
    row.title_i18n = {"de": "Personalausweis", "en": "Identity card"}
    session.flush()
    return row


def _current_hash(session: Session, document: Document, locale: str = "de") -> str:
    """Return the content hash of the search text of ``document`` in ``locale``."""
    stored = session.scalar(
        select(DocumentSearchText.content_hash).where(
            DocumentSearchText.document_id == document.id, DocumentSearchText.locale == locale
        )
    )
    assert stored is not None, "the refresh wrote no search text"
    return stored


def _store_vector(session: Session, document: Document, model: str) -> None:
    """Store the query vector of ``document`` under ``model``, for the German text as it is now."""
    session.add(
        DocumentEmbedding(
            document_id=document.id,
            model=model,
            locale="de",
            dim=EMBEDDING_DIM,
            text_hash=_current_hash(session, document),
            embedding=list(query_vector()),
        )
    )
    session.flush()


def _ids(client: TestClient[Litestar], query: str) -> set[str]:
    """Return the ids of the public list for ``query`` in German."""
    response = client.get(SEARCH_URL, params={"q": query, "locale": "de"})
    assert response.status_code == 200, response.text
    return {card["id"] for card in response.json()["items"]}


def test_hybrid_search_finds_a_registry_item_by_meaning(
    machine_client: TestClient[Litestar],
    machine_key: str,
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
    embedder: None,
) -> None:
    """Happy path: with a stored vector, a query whose word is in no item text finds the item through its vector."""
    identity_card = _identity_card(db_session, country)
    refresh(machine_client, machine_key)
    _store_vector(db_session, identity_card, settings.embedding_model)

    assert _ids(machine_client, "Reisepass") == {str(identity_card.id)}


def test_hybrid_search_ignores_a_vector_of_another_model(
    machine_client: TestClient[Litestar],
    machine_key: str,
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
    embedder: None,
) -> None:
    """Negative path: an item whose only vector is of another model is not found, and a control with the model is.

    The control item is asserted first so that the test fails for the missing vector leg, not for an empty list.
    """
    control = _identity_card(db_session, country)
    other = item(db_session, country, "Meldebescheinigung")
    refresh(machine_client, machine_key)
    _store_vector(db_session, control, settings.embedding_model)
    _store_vector(db_session, other, OTHER_MODEL)

    found = _ids(machine_client, "Reisepass")

    assert str(control.id) in found
    assert str(other.id) not in found


def test_hybrid_search_never_returns_a_merged_item(
    machine_client: TestClient[Litestar],
    machine_key: str,
    db_session: Session,
    country: Jurisdiction,
    registry_source: None,
    embedder: None,
) -> None:
    """Negative path: an item merged into another keeps its vector, and the vector leg does not return it.

    The control item is asserted first, so that the test fails for the vector leg and not for an empty list.
    """
    control = _identity_card(db_session, country)
    merged = item(db_session, country, "Meldebescheinigung")
    refresh(machine_client, machine_key)
    _store_vector(db_session, control, settings.embedding_model)
    _store_vector(db_session, merged, settings.embedding_model)
    merged.merged_into_id = control.id
    db_session.flush()

    found = _ids(machine_client, "Reisepass")

    assert str(control.id) in found
    assert str(merged.id) not in found


def test_due_embeddings_lists_each_item_without_a_current_vector(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: the due list names the item with its German text (read from the blob) and the hash it was built from."""
    identity_card = _identity_card(db_session, country)
    refresh(machine_client, machine_key)

    response = machine_client.get(DUE_URL, params={"limit": 50}, headers={"X-API-Key": machine_key})

    assert response.status_code == 200, response.text
    due = [row for row in response.json()["items"] if row["document_id"] == str(identity_card.id)]
    expected = {(locale, _current_hash(db_session, identity_card, locale)) for locale in ("de", "en")}
    assert {(row["locale"], row["text_hash"]) for row in due} == expected
    german = next(row["text"] for row in due if row["locale"] == "de")
    assert "Personalausweis" in german


def test_put_embeddings_stores_a_current_vector_and_the_item_leaves_the_due_list(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: a vector of the configured model and the current hash is stored; only the other locale stays due."""
    identity_card = _identity_card(db_session, country)
    refresh(machine_client, machine_key)
    vector = {
        "document_id": str(identity_card.id),
        "locale": "de",
        "text_hash": _current_hash(db_session, identity_card),
        "embedding": list(query_vector()),
    }

    response = machine_client.put(
        PUT_URL,
        json={"model": settings.embedding_model, "vectors": [vector]},
        headers={"X-API-Key": machine_key},
    )

    assert response.status_code == 200, response.text
    assert [row["outcome"] for row in response.json()["items"]] == ["stored"]
    due = machine_client.get(DUE_URL, params={"limit": 50}, headers={"X-API-Key": machine_key}).json()["items"]
    assert {row["locale"] for row in due if row["document_id"] == str(identity_card.id)} == {"en"}


def test_put_embeddings_rejects_a_wrong_model_and_a_stale_hash(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: a request of another model is rejected whole, a stale hash answers stale, and no row is written."""
    identity_card = _identity_card(db_session, country)
    refresh(machine_client, machine_key)
    current = _current_hash(db_session, identity_card)
    vector = {
        "document_id": str(identity_card.id),
        "locale": "de",
        "text_hash": current,
        "embedding": list(query_vector()),
    }

    wrong_model = machine_client.put(
        PUT_URL, json={"model": OTHER_MODEL, "vectors": [vector]}, headers={"X-API-Key": machine_key}
    )
    stale = {**vector, "text_hash": "0" * 64}
    stale_hash = machine_client.put(
        PUT_URL, json={"model": settings.embedding_model, "vectors": [stale]}, headers={"X-API-Key": machine_key}
    )

    assert [row["outcome"] for row in wrong_model.json()["items"]] == ["rejected"]
    assert [row["outcome"] for row in stale_hash.json()["items"]] == ["stale"]
    stored = db_session.scalars(
        select(DocumentEmbedding).where(DocumentEmbedding.document_id == identity_card.id)
    ).all()
    assert stored == []


def test_due_embeddings_answers_503_when_the_store_is_down(
    machine_client: TestClient[Litestar],
    machine_key: str,
    db_session: Session,
    country: Jurisdiction,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative path: when the blob of a due text cannot be read, the route answers the typed 503 and stores nothing."""
    _identity_card(db_session, country)
    refresh(machine_client, machine_key)
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: ReadOutageStore())

    response = machine_client.get(DUE_URL, params={"limit": 50}, headers={"X-API-Key": machine_key})

    assert response.status_code == 503, response.text
    assert db_session.scalars(select(DocumentEmbedding)).all() == []


def _text_key(session: Session, document: Document, locale: str = "de") -> str:
    """Return the storage key of the search-text blob of ``document`` in ``locale``."""
    key = session.scalar(
        select(DocumentSearchText.text_storage_key).where(
            DocumentSearchText.document_id == document.id, DocumentSearchText.locale == locale
        )
    )
    assert key is not None, "the refresh wrote no search text"
    return key


def _corrupt_german_text(session: Session, document: Document) -> None:
    """Overwrite the German search-text blob of ``document`` with bytes that do not hash to its pointer."""
    object_store_provider.get_object_store().put(
        _text_key(session, document), b'{"text":"altered"}', "application/json"
    )


def _due_page(client: TestClient[Litestar], key: str, **params: int | str) -> dict[str, Any]:
    """Return one due page as JSON, and fail with the body when the route does not answer 200."""
    response = client.get(DUE_URL, params=params, headers={"X-API-Key": key})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _in_id_order(session: Session, country: Jurisdiction, *names: str) -> list[Document]:
    """Insert one registry item per name and return them in ascending id, the order of the due list."""
    return sorted((item(session, country, name) for name in names), key=lambda row: row.id)


def test_due_page_skips_a_corrupt_text_and_counts_it(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: a corrupt text is skipped and counted, and the other due text stays on the page."""
    corrupt, healthy = _in_id_order(db_session, country, "Personalausweis", "Reisepass")
    refresh(machine_client, machine_key)
    _corrupt_german_text(db_session, corrupt)

    page = _due_page(machine_client, machine_key, limit=50)

    assert page["skipped_corrupt"] == 1
    assert [(row["document_id"], row["locale"]) for row in page["items"]] == [(str(healthy.id), "de")]


def test_a_page_of_corrupt_rows_still_returns_the_next_cursor(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Happy path: a page whose only text is corrupt holds no item and names the next cursor, and the next page serves the rest."""
    corrupt, healthy = _in_id_order(db_session, country, "Personalausweis", "Reisepass")
    refresh(machine_client, machine_key)
    _corrupt_german_text(db_session, corrupt)

    first = _due_page(machine_client, machine_key, limit=1)
    second = _due_page(machine_client, machine_key, limit=1, cursor=first["next_cursor"])

    assert first["items"] == []
    assert first["skipped_corrupt"] == 1
    assert first["next_cursor"] == str(corrupt.id)
    assert [row["document_id"] for row in second["items"]] == [str(healthy.id)]


def test_a_missing_text_blob_still_answers_503_and_writes_nothing(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: a missing text blob answers 503, nothing is skipped, and no vector is written."""
    row = item(db_session, country, "Personalausweis")
    refresh(machine_client, machine_key)
    object_store_provider.get_object_store().delete(_text_key(db_session, row))

    response = machine_client.get(DUE_URL, params={"limit": 50}, headers={"X-API-Key": machine_key})

    assert response.status_code == 503, response.text
    assert db_session.scalars(select(DocumentEmbedding)).all() == []


def test_a_skipped_row_gets_no_vector(
    machine_client: TestClient[Litestar], machine_key: str, db_session: Session, country: Jurisdiction
) -> None:
    """Negative path: a run posts the vectors of the texts it received, no vector exists for the skipped text, and the next page counts it again."""
    corrupt, healthy = _in_id_order(db_session, country, "Personalausweis", "Reisepass")
    refresh(machine_client, machine_key)
    _corrupt_german_text(db_session, corrupt)
    page = _due_page(machine_client, machine_key, limit=50)
    vectors = [
        {
            "document_id": row["document_id"],
            "locale": row["locale"],
            "text_hash": row["text_hash"],
            "embedding": list(query_vector()),
        }
        for row in page["items"]
    ]

    machine_client.put(
        PUT_URL, json={"model": settings.embedding_model, "vectors": vectors}, headers={"X-API-Key": machine_key}
    )

    stored = db_session.scalars(select(DocumentEmbedding.document_id)).all()
    assert corrupt.id not in stored
    assert stored == [healthy.id]
    again = _due_page(machine_client, machine_key, limit=50)
    assert again["skipped_corrupt"] == 1
