"""Excerpt bundle per candidate (S6): written before the mention and edge rows, and pointed at by the candidate."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from app.db import engine as db_engine
from app.models.discovery import (
    CatalogueService,
    DiscoveryCandidateEdge,
    DiscoveryCandidateMention,
    DiscoveryDocumentCandidate,
)
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.object_store import provider as object_store_provider
from app.shared.static_content import StaticContentPointer, StaticContentStore
from litestar import Litestar
from litestar.testing import TestClient
from pydantic import JsonValue
from sqlalchemy import event, func, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from test_discovery_candidate_edges_api import EDGES_URL
from test_discovery_candidate_edges_api import _item as _edge_item
from test_discovery_candidates_api import MENTIONS_URL
from test_discovery_candidates_api import _item as _mention_item
from test_discovery_machine_api import _issue_key, client  # noqa: F401

BUNDLE_PREFIX = "excerpt-bundle/"
PARENT_TITLE = "Antrag"
REQUIRED_TITLE = "Meldebescheinigung"
MENTION_EXCERPT = "Bitte bringen Sie Ihren Personalausweis mit."


class _RefusingStore(InMemoryObjectStore):
    """A store that refuses every put and every get, as an outage or a binding metering cap does."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Refuse the write without storing anything."""
        raise ObjectStoreUnavailableError("Object store refused the write")

    def get(self, key: str) -> bytes:
        """Refuse the read: the write path reads the bundle it merges into before it puts the new one."""
        raise ObjectStoreUnavailableError("Object store refused the read")


def _serve(monkeypatch: pytest.MonkeyPatch, served: InMemoryObjectStore | None) -> None:
    """Serve ``served`` to the discovery routes for the discovery routes; ``None`` leaves object storage unconfigured."""
    if served is None:
        monkeypatch.setattr(object_store_provider, "get_object_store", lambda: None)
        return
    monkeypatch.setattr(object_store_provider, "get_object_store", lambda: served)


@pytest.fixture
def store(client: TestClient[Litestar], monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:  # noqa: F811
    """Serve one in-memory store to the discovery routes, and return it so tests can read the blobs."""
    served = InMemoryObjectStore()
    _serve(monkeypatch, served)
    return served


def _post_mentions(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    return client.post(MENTIONS_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _post_edges(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    return client.post(EDGES_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _count(db_session: Session, model: type) -> int:
    return int(db_session.scalar(select(func.count()).select_from(model)) or 0)


def _candidate(db_session: Session, key: str) -> DiscoveryDocumentCandidate:
    return db_session.scalars(select(DiscoveryDocumentCandidate).where(DiscoveryDocumentCandidate.key == key)).one()


def _bundle_keys(store: InMemoryObjectStore) -> list[str]:
    return [key for key in store.stored_keys() if key.startswith(BUNDLE_PREFIX)]


def _bundle_of(store: InMemoryObjectStore, candidate: DiscoveryDocumentCandidate) -> dict[str, JsonValue]:
    assert candidate.excerpt_bundle_storage_key is not None
    assert candidate.excerpt_bundle_sha256 is not None
    assert candidate.excerpt_bundle_size_bytes is not None
    pointer = StaticContentPointer(
        storage_key=candidate.excerpt_bundle_storage_key,
        content_sha256=candidate.excerpt_bundle_sha256,
        size_bytes=candidate.excerpt_bundle_size_bytes,
    )
    body = StaticContentStore(store).get_json(pointer)
    assert isinstance(body, dict)
    return body


def _two_titles(client: TestClient[Litestar], key: str, catalogue: CatalogueService) -> None:  # noqa: F811
    """Mention the parent and the required candidate of one edge in the same procedure."""
    _post_mentions(
        client,
        key,
        _mention_item(catalogue, title_i18n={"de": PARENT_TITLE}),
        _mention_item(catalogue, title_i18n={"de": REQUIRED_TITLE}, source_field="details[1]"),
    )


def test_mention_post_writes_the_bundle_and_points_the_candidate_at_it(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)

    response = _post_mentions(client, key, _mention_item(catalogue))

    assert response.status_code == 200
    assert len(_bundle_keys(store)) == 1
    assert _bundle_of(store, _candidate(db_session, "personalausweis")) == {
        f"mention:{catalogue.id}:required:details[0]": {"excerpt": MENTION_EXCERPT, "condition": None}
    }


def test_edge_post_writes_a_bundle_for_each_endpoint(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _two_titles(client, key, catalogue)
    bundles_before = len(_bundle_keys(store))

    response = _post_edges(client, key, _edge_item(catalogue, PARENT_TITLE, REQUIRED_TITLE))

    assert response.status_code == 200
    assert len(_bundle_keys(store)) == bundles_before + 2
    parent = _candidate(db_session, "antrag")
    required = _candidate(db_session, "meldebescheinigung")
    stated = f"edge:{parent.id}:{required.id}:{catalogue.id}"
    assert stated in _bundle_of(store, parent)
    assert stated in _bundle_of(store, required)


def test_second_procedure_keeps_the_first_excerpt_in_the_bundle(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    first = _catalogue(db_session, external_id="svc-a")
    second = _catalogue(db_session, external_id="svc-b")
    second.jurisdiction_id = first.jurisdiction_id
    db_session.flush()
    _post_mentions(client, key, _mention_item(first))
    assert len(_bundle_keys(store)) == 1

    _post_mentions(client, key, _mention_item(second, excerpt="Zweiter Text."))

    assert set(_bundle_of(store, _candidate(db_session, "personalausweis")).keys()) == {
        f"mention:{first.id}:required:details[0]",
        f"mention:{second.id}:required:details[0]",
    }


def test_refused_bundle_put_writes_no_mention_row(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _serve(monkeypatch, _RefusingStore())

    response = _post_mentions(client, key, _mention_item(catalogue))

    assert response.status_code == 503
    assert _count(db_session, DiscoveryCandidateMention) == 0
    assert _count(db_session, DiscoveryDocumentCandidate) == 0


def test_refused_bundle_put_writes_no_edge_row(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _two_titles(client, key, catalogue)
    _serve(monkeypatch, _RefusingStore())

    response = _post_edges(client, key, _edge_item(catalogue, PARENT_TITLE, REQUIRED_TITLE))

    assert response.status_code == 503
    assert _count(db_session, DiscoveryCandidateEdge) == 0


def test_unconfigured_store_refuses_edges_before_any_row(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _two_titles(client, key, catalogue)
    _serve(monkeypatch, None)

    response = _post_edges(client, key, _edge_item(catalogue, PARENT_TITLE, REQUIRED_TITLE))

    assert response.status_code == 503
    assert _count(db_session, DiscoveryCandidateEdge) == 0


@contextmanager
def _captured_sql() -> Iterator[list[str]]:
    """Record, in order, the SQL statements that the engine runs inside the block."""
    statements: list[str] = []

    def record(_conn: Connection, _cursor: object, statement: str, *_rest: object) -> None:
        statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(db_engine, "before_cursor_execute", record)


def test_existing_candidate_is_locked_before_its_excerpts_are_read(
    client: TestClient[Litestar],  # noqa: F811
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue))

    with _captured_sql() as statements:
        _post_mentions(client, key, _mention_item(catalogue, excerpt="Neuer Text."))

    locks = [index for index, sql in enumerate(statements) if "FOR UPDATE" in sql]
    reads = [index for index, sql in enumerate(statements) if "discovery_candidate_mention" in sql and "SELECT" in sql]
    assert locks, "the candidate row is not locked before its stored excerpts are read"
    assert locks[0] < reads[0]


def test_unknown_catalogue_row_takes_no_lock_and_writes_no_bundle(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)

    with _captured_sql() as statements:
        response = _post_mentions(client, key, _mention_item(catalogue, catalogue_service_id=str(uuid.uuid4())))

    assert response.status_code >= 400
    assert not [sql for sql in statements if "FOR UPDATE" in sql]
    assert _bundle_keys(store) == []
