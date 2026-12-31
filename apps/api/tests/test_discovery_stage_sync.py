"""Pin catalogue stage derivation and the statement cost of advance_stage on the write path."""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from app.db import engine as db_engine
from app.features.discovery.domain.pipeline import PipelineStage
from app.features.discovery.repositories import DiscoveryRepository, FetchLogEntry, TaskTarget
from app.features.discovery.services.catalogue_upsert import CatalogueUpsertService
from app.features.discovery.services.claim import ClaimService
from app.features.discovery.services.stage_sync import advance_stage, derive_stage_for
from app.models.discovery import (
    CatalogueService,
    DiscoveryClaimKind,
    DiscoverySource,
    DiscoveryTaskKind,
)
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.schema.discovery.machine import (
    CatalogueBatchItem,
    CatalogueBatchRequest,
    ClaimAppendRequest,
    FetchLogAppendRequest,
)
from app.shared.object_store import InMemoryObjectStore
from sqlalchemy import event
from sqlalchemy.orm import Session

from claim_blob_support import blob_draft
from machine_support import machine_service

PORTAL = "https://example.gov/portal"
PAYLOAD = {"title_i18n": {"de": "Ausweis"}, "official_url": "https://example.gov/doc"}
_CLAIM_PAYLOAD_COLUMN = re.compile(r"discovery_claim\.payload\b")
Recorded = list[tuple[str, int]]


@pytest.fixture
def repo(db_session: Session) -> DiscoveryRepository:
    return DiscoveryRepository(db_session)


@pytest.fixture
def store() -> InMemoryObjectStore:
    """One store for the claim blobs of a test, shared by the claim helper and the stage derivation."""
    return InMemoryObjectStore()


@pytest.fixture
def country(db_session: Session) -> Jurisdiction:
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "T"}, code=f"C{uuid.uuid4().hex[:8]}")
    db_session.add(row)
    db_session.flush()
    return row


def _catalogue(
    repo: DiscoveryRepository,
    country: Jurisdiction,
    *,
    portal_url: str | None = PORTAL,
    external_id: str = "svc-1",
) -> CatalogueService:
    item = CatalogueBatchItem(
        source=DiscoverySource.FIM,
        external_id=external_id,
        jurisdiction_id=country.id,
        title_i18n={"de": "Alt"},
        portal_url=portal_url,
    )
    row, _ = CatalogueUpsertService(repo, InMemoryObjectStore()).upsert(item)
    return row


def _task(repo: DiscoveryRepository, cat: CatalogueService) -> uuid.UUID:
    target = TaskTarget(catalogue_service_id=cat.id, kind=DiscoveryTaskKind.FETCH_URL, target_url=PORTAL)
    return repo.insert_task(target).id


def _fetch_log(repo: DiscoveryRepository, task_id: uuid.UUID) -> None:
    entry = FetchLogEntry(
        discovery_task_id=task_id,
        http_status=200,
        content_type="text/html",
        byte_length=10,
        error_message=None,
        fetched_at=datetime.now(UTC),
    )
    repo.append_fetch_log(entry)


def _entity_id(repo: DiscoveryRepository, cat: CatalogueService) -> uuid.UUID:
    return repo.upsert_entity(catalogue_service_id=cat.id, canonical_url="https://e.gov/a", label=None)[0].id


def _claim(
    repo: DiscoveryRepository,
    store: InMemoryObjectStore,
    entity_id: uuid.UUID,
    kind: DiscoveryClaimKind,
    payload: dict[str, object],
) -> None:
    ClaimService(repo).append_claim(blob_draft(store, entity_id, kind, payload))


class CountingStore(InMemoryObjectStore):
    """Counts each get, so a test can pin how many blobs one stage derivation reads."""

    def __init__(self) -> None:
        """Start empty with no read counted."""
        super().__init__()
        self.gets = 0

    def get(self, key: str) -> bytes:
        """Count the read, then return the object."""
        self.gets += 1
        return super().get(key)


def _stored_stage(db_session: Session, catalogue_id: uuid.UUID) -> str:
    row = db_session.get(CatalogueService, catalogue_id)
    assert row is not None
    return row.pipeline_stage


@contextmanager
def _recorded_statements() -> Iterator[Recorded]:
    """Yield a list that collects ``(statement, rowcount)`` for every cursor execute on the engine."""
    seen: Recorded = []

    def record(_conn: object, cursor: object, statement: str, *_args: object) -> None:
        seen.append((statement, int(getattr(cursor, "rowcount", 0))))

    event.listen(db_engine, "after_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(db_engine, "after_cursor_execute", record)


def _selects(seen: Recorded) -> list[str]:
    return [text for text, _ in seen if text.lstrip().upper().startswith("SELECT")]


def _claim_rows_read(seen: Recorded) -> int:
    return sum(
        rows for text, rows in seen if text.lstrip().upper().startswith("SELECT") and _CLAIM_PAYLOAD_COLUMN.search(text)
    )


# Characterisation: stage derivation on the unchanged code.


def test_derive_stage_for_returns_T0_for_a_bare_catalogue_row(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T0


def test_derive_stage_for_returns_T1_with_a_task(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _task(repo, cat)
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T1


def test_derive_stage_for_returns_T2_with_a_fetch_log(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _fetch_log(repo, _task(repo, cat))
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T2


def test_derive_stage_for_returns_T3_with_an_unresolvable_claim(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _claim(repo, store, _entity_id(repo, cat), DiscoveryClaimKind.NEW_DOCUMENT, {"title_i18n": {"de": "x"}})
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T3


def test_derive_stage_for_returns_T4_with_only_resolvable_emit_claims(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _claim(repo, store, _entity_id(repo, cat), DiscoveryClaimKind.NEW_DOCUMENT, PAYLOAD)
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T4


def test_metadata_only_claims_stay_T3(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _claim(repo, store, _entity_id(repo, cat), DiscoveryClaimKind.METADATA, {"kurztext": "Kurz"})
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T3


def test_new_document_claim_without_official_url_is_not_resolvable(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    entity_id = _entity_id(repo, cat)
    _claim(repo, store, entity_id, DiscoveryClaimKind.NEW_DOCUMENT, {"title_i18n": {"de": "x"}})
    _claim(repo, store, entity_id, DiscoveryClaimKind.NEW_DOCUMENT, {"official_url": "https://example.gov/x"})
    assert derive_stage_for(repo, cat.id, store) is PipelineStage.T3


def test_derive_stage_for_unknown_catalogue_id_is_T0(repo: DiscoveryRepository, store: InMemoryObjectStore) -> None:
    assert derive_stage_for(repo, uuid.uuid4(), store) is PipelineStage.T0


def test_advance_stage_raises_but_never_lowers(
    repo: DiscoveryRepository, country: Jurisdiction, db_session: Session, store: InMemoryObjectStore
) -> None:
    done = _catalogue(repo, country, external_id="done")
    done.pipeline_stage = "T4"
    advance_stage(repo, done, store)
    assert done.pipeline_stage == "T4"

    fresh = _catalogue(repo, country, external_id="fresh")
    _task(repo, fresh)
    advance_stage(repo, fresh, store)
    assert fresh.pipeline_stage == "T1"


def test_batch_upsert_advances_stage_to_T1_for_item_with_portal_url(
    repo: DiscoveryRepository, country: Jurisdiction, db_session: Session
) -> None:
    item = CatalogueBatchItem(
        source=DiscoverySource.FIM,
        external_id="svc-1",
        jurisdiction_id=country.id,
        title_i18n={"de": "Alt"},
        portal_url=PORTAL,
    )
    machine_service(repo).batch_upsert(CatalogueBatchRequest(items=[item]))
    row = db_session.query(CatalogueService).filter_by(external_id="svc-1").one()
    assert row.pipeline_stage == "T1"


def test_batch_upsert_without_portal_url_stays_T0(
    repo: DiscoveryRepository, country: Jurisdiction, db_session: Session
) -> None:
    item = CatalogueBatchItem(
        source=DiscoverySource.FIM,
        external_id="svc-1",
        jurisdiction_id=country.id,
        title_i18n={"de": "Alt"},
        portal_url=None,
    )
    machine_service(repo).batch_upsert(CatalogueBatchRequest(items=[item]))
    row = db_session.query(CatalogueService).filter_by(external_id="svc-1").one()
    assert row.pipeline_stage == "T0"


def test_append_fetch_log_advances_to_T2(repo: DiscoveryRepository, country: Jurisdiction, db_session: Session) -> None:
    cat = _catalogue(repo, country)
    task_id = _task(repo, cat)
    machine_service(repo).append_fetch_log(task_id, FetchLogAppendRequest(http_status=200))
    assert _stored_stage(db_session, cat.id) == "T2"


def test_append_claim_advances_to_T3_then_T4(
    repo: DiscoveryRepository, country: Jurisdiction, db_session: Session
) -> None:
    cat = _catalogue(repo, country)
    entity_id = _entity_id(repo, cat)
    service = machine_service(repo)
    service.append_claim(ClaimAppendRequest(discovery_entity_id=entity_id, kind=DiscoveryClaimKind.METADATA))
    assert _stored_stage(db_session, cat.id) == "T3"
    service.append_claim(
        ClaimAppendRequest(discovery_entity_id=entity_id, kind=DiscoveryClaimKind.NEW_DOCUMENT, payload=PAYLOAD)
    )
    assert _stored_stage(db_session, cat.id) == "T4"


def test_enqueue_for_service_returns_task_when_task_already_exists(
    repo: DiscoveryRepository, country: Jurisdiction
) -> None:
    cat = _catalogue(repo, country)
    first = machine_service(repo)._queue.enqueue_for_service(cat)
    second = machine_service(repo)._queue.enqueue_for_service(cat)
    assert first is not None
    assert second is not None
    assert second.id == first.id


# Characterisation: the three repository additions.


def test_catalogue_has_tasks_true_and_false(repo: DiscoveryRepository, country: Jurisdiction) -> None:
    cat = _catalogue(repo, country)
    other = _catalogue(repo, country, external_id="svc-2")
    _task(repo, cat)
    assert repo.catalogue_has_tasks(cat.id) is True
    assert repo.catalogue_has_tasks(other.id) is False


def test_catalogue_has_fetch_log_true_and_false(repo: DiscoveryRepository, country: Jurisdiction) -> None:
    cat = _catalogue(repo, country)
    other = _catalogue(repo, country, external_id="svc-2")
    _fetch_log(repo, _task(repo, cat))
    assert repo.catalogue_has_fetch_log(cat.id) is True
    assert repo.catalogue_has_fetch_log(other.id) is False


def test_claim_projection_returns_id_kind_and_pointer_only(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    """Characterisation (S17): the stage read selects each claim's id, kind and pointer, and no inline payload."""
    cat = _catalogue(repo, country)
    entity_id = _entity_id(repo, cat)
    _claim(repo, store, entity_id, DiscoveryClaimKind.NEW_DOCUMENT, PAYLOAD)
    [(claim_id, kind, pointer)] = repo.catalogue_claim_kinds_and_pointers(cat.id)
    assert kind is DiscoveryClaimKind.NEW_DOCUMENT
    assert pointer is not None and pointer["storage_key"]
    assert claim_id is not None


# Red: statement and row cost of the write path.


def test_advance_stage_issues_at_most_three_selects(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _fetch_log(repo, _task(repo, cat))
    _claim(repo, store, _entity_id(repo, cat), DiscoveryClaimKind.METADATA, {"kurztext": "Kurz"})
    with _recorded_statements() as seen:
        advance_stage(repo, cat, store)
    selects = _selects(seen)
    assert len(selects) <= 3
    assert any("EXISTS" in text.upper() for text in selects)
    claim_selects = [text for text in selects if "discovery_claim" in text]
    assert claim_selects
    assert all("discovery_claim.created_at" not in text for text in claim_selects)


def test_appending_n_claims_reads_blobs_only_until_the_stage_reaches_T4(
    repo: DiscoveryRepository, country: Jurisdiction, db_session: Session
) -> None:
    """Happy path (D-53): the first resolvable new_document reads its blob once and reaches T4; later appends read none."""
    cat = _catalogue(repo, country)
    entity_id = _entity_id(repo, cat)
    store = CountingStore()
    service = machine_service(repo, store)
    reads_per_append: list[int] = []
    for i in range(5):
        payload = {"title_i18n": {"de": f"Ausweis {i}"}, "official_url": f"https://example.gov/doc-{i}"}
        before = store.gets
        service.append_claim(
            ClaimAppendRequest(discovery_entity_id=entity_id, kind=DiscoveryClaimKind.NEW_DOCUMENT, payload=payload)
        )
        reads_per_append.append(store.gets - before)
    assert _stored_stage(db_session, cat.id) == "T4"
    assert reads_per_append == [1, 0, 0, 0, 0]


def test_advance_stage_issues_no_stage_queries_once_T4(
    repo: DiscoveryRepository, country: Jurisdiction, store: InMemoryObjectStore
) -> None:
    cat = _catalogue(repo, country)
    _claim(repo, store, _entity_id(repo, cat), DiscoveryClaimKind.NEW_DOCUMENT, PAYLOAD)
    cat.pipeline_stage = "T4"
    with _recorded_statements() as seen:
        advance_stage(repo, cat, store)
    assert _selects(seen) == []
