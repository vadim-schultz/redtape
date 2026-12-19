"""Excerpt readers (S6b): card, link and detail reads take their excerpts from the candidate's bundle, not its rows."""

from __future__ import annotations

from typing import Any

import app.features.discovery.dependencies as discovery_dependencies
import pytest
from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.shared.object_store import InMemoryObjectStore, MeteredObjectStore, ObjectStoreUnavailableError, noop_meter
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from test_discovery_candidate_edges_api import EDGES_URL
from test_discovery_candidate_edges_api import _item as _edge_item
from test_discovery_candidates_api import MENTIONS_URL
from test_discovery_candidates_api import _item as _mention_item
from test_discovery_machine_api import _issue_key, client  # noqa: F401

CANDIDATE_URL = "/api/v1/candidates"
PARENT_TITLE = "Antrag"
REQUIRED_TITLE = "Meldebescheinigung"
BUNDLE_MENTION_TEXT = "Bitte bringen Sie Ihren Personalausweis mit."
BUNDLE_EDGE_TEXT = "Zum Antrag bringen Sie die Meldebescheinigung mit."
STALE_ROW_TEXT = "Veralteter Text aus der Zeile."


class _ReadDownStore(InMemoryObjectStore):
    """A store that accepts writes but refuses every read, as an outage on the read path does."""

    def get(self, key: str) -> bytes:
        """Refuse the read without returning anything."""
        raise ObjectStoreUnavailableError("Object store refused the read")


@pytest.fixture
def store(client: TestClient[Litestar], monkeypatch: pytest.MonkeyPatch) -> InMemoryObjectStore:  # noqa: F811
    """Serve one in-memory store to the discovery and candidate routes, so the writes and the reads share it."""
    served = InMemoryObjectStore()
    _serve(monkeypatch, served)
    return served


def _serve(monkeypatch: pytest.MonkeyPatch, served: InMemoryObjectStore) -> None:
    """Serve ``served`` under the no-op meter, as the metered provider does for every route."""
    monkeypatch.setattr(
        discovery_dependencies, "get_object_store", lambda meter=noop_meter: MeteredObjectStore(served, meter)
    )


def _post_mentions(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    return client.post(MENTIONS_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _post_edges(client: TestClient[Litestar], key: str, *items: dict[str, object]):  # noqa: F811
    return client.post(EDGES_URL, json={"items": list(items)}, headers={"X-API-Key": key})


def _candidate(db_session: Session, key: str) -> DiscoveryDocumentCandidate:
    return db_session.query(DiscoveryDocumentCandidate).filter(DiscoveryDocumentCandidate.key == key).one()


def _overwrite_rows(db_session: Session) -> None:
    """Replace the excerpt of every mention and edge row, so a reader that takes the row text shows the stale text."""
    db_session.execute(update(DiscoveryCandidateMention).values(excerpt=STALE_ROW_TEXT))
    db_session.execute(update(DiscoveryCandidateEdge).values(excerpt=STALE_ROW_TEXT))
    db_session.flush()


def _detail(api: TestClient[Litestar], candidate_id: object) -> dict[str, Any]:
    """Return the public detail of one candidate, which carries its card and both neighbour lists."""
    response = api.get(f"{CANDIDATE_URL}/{candidate_id}")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_best_mention_excerpt_reads_from_bundle(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    _overwrite_rows(db_session)

    body = _detail(client, _candidate(db_session, "personalausweis").id)

    assert body["description"] == BUNDLE_MENTION_TEXT


def test_missing_bundle_returns_empty_description_not_500(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue))
    candidate = _candidate(db_session, "personalausweis")
    candidate.excerpt_bundle_storage_key = None
    candidate.excerpt_bundle_sha256 = None
    candidate.excerpt_bundle_size_bytes = None
    db_session.flush()

    body = _detail(client, candidate.id)

    assert body["description"] == ""


def test_link_reader_takes_edge_excerpt_from_bundle(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(
        client,
        key,
        _mention_item(catalogue, title_i18n={"de": PARENT_TITLE}),
        _mention_item(catalogue, title_i18n={"de": REQUIRED_TITLE}, source_field="details[1]"),
    )
    _post_edges(client, key, _edge_item(catalogue, PARENT_TITLE, REQUIRED_TITLE))
    _overwrite_rows(db_session)

    body = _detail(client, _candidate(db_session, "antrag").id)

    assert [neighbour["excerpt"] for neighbour in body["ingress"]] == [BUNDLE_EDGE_TEXT]


def test_unavailable_store_on_read_returns_empty_excerpt_not_500(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(
        client,
        key,
        _mention_item(catalogue, title_i18n={"de": PARENT_TITLE}),
        _mention_item(catalogue, title_i18n={"de": REQUIRED_TITLE}, source_field="details[1]"),
    )
    _post_edges(client, key, _edge_item(catalogue, PARENT_TITLE, REQUIRED_TITLE))
    _serve(monkeypatch, _ReadDownStore())

    body = _detail(client, _candidate(db_session, "antrag").id)

    assert [neighbour["excerpt"] for neighbour in body["ingress"]] == [""]
