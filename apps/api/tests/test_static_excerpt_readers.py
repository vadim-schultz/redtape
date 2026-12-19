"""Excerpt readers (S6b): card, link and detail reads take their excerpts from the candidate's bundle, not its rows."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

import app.features.discovery.dependencies as discovery_dependencies
import pytest
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_page_reader import member_excerpts
from app.features.resolution.services.queue import ResolutionQueue
from app.features.search.domain.results import RefreshTotals
from app.features.search.services.search import SearchTextService
from app.features.translation.repositories.source import SourceRepository
from app.features.translation.services.units import CandidateUnits
from app.models.discovery import DiscoveryCandidateEdge, DiscoveryCandidateMention, DiscoveryDocumentCandidate
from app.models.resolution import DocumentMember
from app.models.search import CANONICAL_LOCALE, CandidateSearchText
from app.shared.object_store import InMemoryObjectStore, MeteredObjectStore, ObjectStoreUnavailableError, noop_meter
from litestar import Litestar
from litestar.testing import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from excerpt_bundle_support import write_bundle
from features.resolution.controllers.support import fixed_clock, make_resolver, new_key_id
from features.resolution.test_document_summary_synthesis import EXCERPTS, summarisable_document
from test_discovery_candidate_edges_api import EDGES_URL
from test_discovery_candidate_edges_api import _item as _edge_item
from test_discovery_candidates_api import MENTIONS_URL
from test_discovery_candidates_api import _item as _mention_item
from test_discovery_machine_api import _issue_key, client  # noqa: F401
from translation_support import task_rows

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


def _has_bundle(db_session: Session, candidate_id: UUID) -> bool:
    """Return whether the candidate row already points at a bundle."""
    candidate = db_session.get(DiscoveryDocumentCandidate, candidate_id)
    assert candidate is not None
    return candidate.excerpt_bundle_storage_key is not None


def _search_text(db_session: Session, candidate_id: UUID) -> str:
    """Return the canonical-locale search text of the candidate."""
    row = db_session.get(CandidateSearchText, (candidate_id, CANONICAL_LOCALE))
    assert row is not None
    return row.text


def _seed_members(db_session: Session, store: InMemoryObjectStore, document_id: UUID) -> None:
    """Write the bundle of every member of the document from its rows, as the S6 writer does."""
    members = db_session.scalars(
        select(DiscoveryDocumentCandidate)
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryDocumentCandidate.id)
        .where(DocumentMember.document_id == document_id)
    ).all()
    for member in members:
        write_bundle(store, db_session, member)


def test_translation_source_takes_excerpt_from_bundle(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    _overwrite_rows(db_session)
    candidate = _candidate(db_session, "personalausweis")

    unit = CandidateUnits(SourceRepository(db_session), store).units_for([candidate.id])[candidate.id]

    assert unit.description == BUNDLE_MENTION_TEXT


def test_unavailable_store_on_read_gives_empty_translation_description(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    candidate = _candidate(db_session, "personalausweis")

    unit = CandidateUnits(SourceRepository(db_session), _ReadDownStore()).read_units([candidate.id])[candidate.id]

    assert unit.description == ""


def test_unavailable_store_on_hash_read_raises_instead_of_an_empty_unit(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    candidate = _candidate(db_session, "personalausweis")
    units = CandidateUnits(SourceRepository(db_session), _ReadDownStore())

    with pytest.raises(ObjectStoreUnavailableError):
        units.units_for([candidate.id])


def test_member_excerpts_read_from_bundle(db_session: Session) -> None:
    document = summarisable_document(db_session)
    store = InMemoryObjectStore()
    _seed_members(db_session, store, document.id)
    _overwrite_rows(db_session)

    excerpts = member_excerpts(DocumentRepository(db_session), ExcerptBundleReader(store), [document.id])[document.id]

    assert sorted(excerpt.text for excerpt in excerpts) == sorted(EXCERPTS)


def test_unavailable_store_on_read_gives_empty_member_excerpts(db_session: Session) -> None:
    document = summarisable_document(db_session)
    _seed_members(db_session, InMemoryObjectStore(), document.id)

    excerpts = member_excerpts(DocumentRepository(db_session), ExcerptBundleReader(_ReadDownStore()), [document.id])

    assert [excerpt.text for excerpt in excerpts[document.id]] == ["", ""]


def test_summary_packet_reads_excerpts_from_bundle(db_session: Session) -> None:
    document = summarisable_document(db_session)
    store = InMemoryObjectStore()
    _seed_members(db_session, store, document.id)
    _overwrite_rows(db_session)
    queue = ResolutionQueue(db_session, make_resolver(), clock=fixed_clock(), object_store=store)

    assert queue.enqueue_summary(document.id)
    (item,) = queue.claim_summaries(new_key_id(db_session), limit=1).items

    assert sorted(item.excerpts) == sorted(EXCERPTS)


def test_unavailable_store_on_read_queues_no_summary_packet(db_session: Session) -> None:
    document = summarisable_document(db_session)
    queue = ResolutionQueue(db_session, make_resolver(), clock=fixed_clock(), object_store=_ReadDownStore())

    queue.enqueue_summary(document.id)

    assert queue.claim_summaries(new_key_id(db_session), limit=1).items == []


def test_search_refresh_reads_the_new_bundle_after_record_mentions(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    bundled_at_refresh: list[bool] = []
    refresh_many = SearchTextService.refresh_many

    def refresh_after_attach(self: SearchTextService, candidate_ids: Iterable[UUID]) -> RefreshTotals:
        ids = list(candidate_ids)
        bundled_at_refresh.extend(_has_bundle(db_session, candidate_id) for candidate_id in ids)
        return refresh_many(self, ids)

    monkeypatch.setattr(SearchTextService, "refresh_many", refresh_after_attach)
    response = _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    candidate = _candidate(db_session, "personalausweis")

    assert response.status_code == 200
    assert bundled_at_refresh == [True]
    assert BUNDLE_MENTION_TEXT in _search_text(db_session, candidate.id)


def test_unavailable_store_on_read_leaves_search_text_without_excerpt(
    client: TestClient[Litestar],  # noqa: F811
    store: InMemoryObjectStore,
    db_session: Session,
) -> None:
    """A refresh whose bundle read fails writes the text without the excerpt and does not raise (D-21)."""
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))
    candidate = _candidate(db_session, "personalausweis")
    assert BUNDLE_MENTION_TEXT in _search_text(db_session, candidate.id)

    SearchTextService.for_session(db_session, _ReadDownStore()).refresh(candidate.id)

    assert BUNDLE_MENTION_TEXT not in _search_text(db_session, candidate.id)


def test_unavailable_store_on_read_refuses_the_mention_write_with_no_task(
    client: TestClient[Litestar],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    db_session: Session,
) -> None:
    """A mention write whose unit hash cannot read its bundle answers 503 and queues no translation task."""
    key = _issue_key(db_session)
    catalogue = _catalogue(db_session)
    _serve(monkeypatch, _ReadDownStore())

    response = _post_mentions(client, key, _mention_item(catalogue, excerpt=BUNDLE_MENTION_TEXT))

    assert response.status_code == 503
    assert task_rows(db_session) == []
