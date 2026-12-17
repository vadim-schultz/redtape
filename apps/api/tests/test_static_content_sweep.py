"""Static content sweep, read cache and retention windows: orphans wait out the grace period, reads hit the cache, windows default to unset."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.retention import DiscoveryRetentionService, RetentionWindows
from app.models.base import Base
from app.models.discovery import (
    DiscoveryCandidateEdge,
    DiscoveryCandidateMention,
    DiscoveryClaim,
    DiscoveryClaimKind,
    DiscoveryEdgeBasis,
    DiscoveryEntity,
)
from app.shared.object_store import InMemoryObjectStore
from app.shared.static_content import StaticContentStore
from app.shared.static_content.sweep import ListingError, StoredObject, delete_orphans, plan_orphans, read_listing
from scripts.sweep_static_content import POINTER_SOURCES, collect_references, main, parse_options
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from discovery_support import _candidate, _catalogue, _mention

NOW = datetime(2026, 12, 17, 12, tzinfo=UTC)
GRACE = timedelta(days=7)
WINDOW = timedelta(days=180)
REFERENCED = "discovery/v1/referenced.png"
YOUNG_ORPHAN = "discovery/v1/young.png"
OLD_ORPHAN = "discovery/v1/old.png"


class _CountingObjectStore(InMemoryObjectStore):
    """In-memory store that counts every get it serves."""

    def __init__(self) -> None:
        """Start empty with no gets counted."""
        super().__init__()
        self.get_calls = 0

    def get(self, key: str) -> bytes:
        """Count one get, then serve the object."""
        self.get_calls += 1
        return super().get(key)


def test_sweep_deletes_unreferenced_blob_older_than_grace() -> None:
    """orphan sweep · an unreferenced blob older than the grace period is planned and deleted."""
    backend = InMemoryObjectStore()
    backend.put(OLD_ORPHAN, b"old", "image/png")
    listing = [StoredObject(key=OLD_ORPHAN, last_modified=NOW - timedelta(days=30))]

    plan = plan_orphans(listing, referenced=set(), now=NOW, grace=GRACE)
    delete_orphans(backend, plan, still_unreferenced=lambda key: True)

    assert plan.orphans == (OLD_ORPHAN,)
    assert backend.stored_keys() == []


def test_recheck_before_delete_deletes_orphan_still_unreferenced() -> None:
    """orphan sweep · an orphan that is still unreferenced at its delete is deleted and counted."""
    backend = InMemoryObjectStore()
    backend.put(OLD_ORPHAN, b"old", "image/png")
    listing = [StoredObject(key=OLD_ORPHAN, last_modified=NOW - timedelta(days=30))]
    plan = plan_orphans(listing, referenced=set(), now=NOW, grace=GRACE)

    deleted = delete_orphans(backend, plan, still_unreferenced=lambda key: True)

    assert deleted == 1
    assert backend.stored_keys() == []


def test_recheck_before_delete_keeps_orphan_that_gained_a_pointer() -> None:
    """orphan sweep · an orphan that gains a pointer between the plan and its delete is kept."""
    backend = InMemoryObjectStore()
    backend.put(OLD_ORPHAN, b"old", "image/png")
    listing = [StoredObject(key=OLD_ORPHAN, last_modified=NOW - timedelta(days=30))]
    plan = plan_orphans(listing, referenced=set(), now=NOW, grace=GRACE)

    deleted = delete_orphans(backend, plan, still_unreferenced=lambda key: False)

    assert deleted == 0
    assert backend.stored_keys() == [OLD_ORPHAN]


def test_sweep_keeps_referenced_blob_and_young_orphan() -> None:
    """orphan sweep · a referenced blob and an unreferenced blob inside the grace period both stay."""
    backend = InMemoryObjectStore()
    backend.put(REFERENCED, b"referenced", "image/png")
    backend.put(YOUNG_ORPHAN, b"young", "image/png")
    listing = [
        StoredObject(key=REFERENCED, last_modified=NOW - timedelta(days=30)),
        StoredObject(key=YOUNG_ORPHAN, last_modified=NOW - timedelta(days=1)),
    ]

    plan = plan_orphans(listing, referenced={REFERENCED}, now=NOW, grace=GRACE)
    delete_orphans(backend, plan, still_unreferenced=lambda key: True)

    assert plan.orphans == ()
    assert plan.kept_referenced == 1
    assert plan.kept_young == 1
    assert backend.stored_keys() == [REFERENCED, YOUNG_ORPHAN]


def test_sweep_accepts_grace_of_one_day_or_more() -> None:
    """sweep grace · a grace period of one day or more is parsed into the window, and the sweep stays a dry run."""
    options = parse_options(["--grace-days", "1", "--listing", "listing.jsonl"])

    assert options.grace == timedelta(days=1)
    assert options.apply is False
    assert options.listing == Path("listing.jsonl")


def test_sweep_refuses_grace_below_one_day() -> None:
    """sweep grace · a grace period below one day is refused before the listing or any delete runs."""
    with pytest.raises(SystemExit):
        parse_options(["--grace-days", "0", "--listing", "listing.jsonl"])


STATIC_OLD = "translations/v1/cand/de/title/old.json"
STATIC_YOUNG = "catalogue-payload/v1/row/young.json"
STATIC_REFERENCED = "translations/v1/cand/de/title/referenced.json"
OUTSIDE_STATIC = "probe/abc/object.html"


def _listing_line(key: str, last_modified: str) -> str:
    """Return one listing line for ``key`` as the operator listing writes it."""
    return json.dumps({"key": key, "size": 3, "last_modified": last_modified})


def test_listing_plans_only_the_old_static_orphan(tmp_path: Path) -> None:
    """listing sweep · of a listing file, only the old unreferenced static blob is planned and deleted."""
    path = tmp_path / "listing.jsonl"
    lines = [
        _listing_line(STATIC_OLD, "2026-11-01T00:00:00Z"),
        _listing_line(STATIC_YOUNG, "2026-12-16T12:00:00Z"),
        _listing_line(STATIC_REFERENCED, "2026-11-01T00:00:00Z"),
        _listing_line(OUTSIDE_STATIC, "2026-11-01T00:00:00Z"),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    backend = InMemoryObjectStore()
    for key in (STATIC_OLD, STATIC_YOUNG, STATIC_REFERENCED, OUTSIDE_STATIC):
        backend.put(key, b"payload", "application/json")

    plan = plan_orphans(read_listing(path), referenced={STATIC_REFERENCED}, now=NOW, grace=GRACE)
    delete_orphans(backend, plan, still_unreferenced=lambda key: True)

    assert plan.orphans == (STATIC_OLD,)
    assert plan.kept_young == 1
    assert plan.kept_referenced == 1
    assert plan.outside_static_kinds == 1
    assert backend.stored_keys() == [STATIC_YOUNG, STATIC_REFERENCED, OUTSIDE_STATIC]


@pytest.mark.parametrize(
    "bad_line",
    [
        json.dumps({"key": STATIC_OLD, "size": 3}),
        json.dumps({"key": STATIC_OLD, "size": 3, "last_modified": "2026-13-45T00:00:00Z"}),
        json.dumps({"key": STATIC_OLD, "size": 3, "last_modified": "2026-11-01T00:00:00"}),
    ],
    ids=["missing-last-modified", "malformed-timestamp", "timestamp-without-offset"],
)
def test_listing_with_bad_line_stops_before_any_pointer_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_line: str
) -> None:
    """listing sweep · a line with no or a malformed last_modified stops the run before any pointer is read or deleted."""
    path = tmp_path / "listing.jsonl"
    path.write_text(_listing_line(STATIC_OLD, "2026-11-01T00:00:00Z") + "\n" + bad_line + "\n", encoding="utf-8")
    pointer_reads: list[str] = []

    def _record_pointer_read(session: object, sources: object) -> set[str]:
        pointer_reads.append("read")
        return set()

    monkeypatch.setattr("scripts.sweep_static_content.collect_references", _record_pointer_read)
    monkeypatch.setattr("scripts.sweep_static_content.require_object_store", lambda: pytest.fail("store touched"))

    with pytest.raises(SystemExit) as refused:
        main(["--grace-days", "7", "--listing", str(path), "--apply"])

    assert "line 2" in str(refused.value.code)
    assert pointer_reads == []


def test_listing_error_names_the_line(tmp_path: Path) -> None:
    """listing sweep · a refused listing names the line that failed, so the operator can find it."""
    path = tmp_path / "listing.jsonl"
    path.write_text(_listing_line(STATIC_OLD, "2026-11-01T00:00:00Z") + '\n{"key": "x"}\n', encoding="utf-8")

    with pytest.raises(ListingError, match="line 2"):
        read_listing(path)


def test_reference_set_includes_catalogue_pointers(db_session: Session) -> None:
    """reference set · the raw payload and description pointers of a catalogue row are references."""
    catalogue = _catalogue(db_session)
    catalogue.raw_payload_storage_key = "catalogue/v1/service-1/raw.json"
    catalogue.description_storage_key = "catalogue/v1/service-1/description.json"
    db_session.flush()

    references = collect_references(db_session, POINTER_SOURCES)

    assert {"catalogue/v1/service-1/raw.json", "catalogue/v1/service-1/description.json"} <= references


def test_reference_set_adds_nothing_for_catalogue_row_without_pointers(db_session: Session) -> None:
    """reference set · a catalogue row with no pointer adds no reference to the set."""
    before = collect_references(db_session, POINTER_SOURCES)

    _catalogue(db_session)

    assert collect_references(db_session, POINTER_SOURCES) == before


def test_cached_read_skips_second_r2_get() -> None:
    """read cache · a second read of one pointer is served from the cache and makes no second get."""
    backend = _CountingObjectStore()
    store = StaticContentStore(backend)
    pointer = store.put_json("catalogue", "service-42", {"title": "Kinderzuschlag"})

    assert store.get_json(pointer) == {"title": "Kinderzuschlag"}
    assert store.get_json(pointer) == {"title": "Kinderzuschlag"}

    assert backend.get_calls == 1


def _seed_rows(db_session: Session, *, days_ago: int) -> None:
    """Insert one claim, one mention and one edge, each created ``days_ago`` days before NOW."""
    catalogue = _catalogue(db_session, external_id=f"svc-{days_ago}")
    entity = DiscoveryEntity(catalogue_service_id=catalogue.id, canonical_url=f"https://portal.example/{days_ago}")
    parent = _candidate(db_session, catalogue, key=f"parent-{days_ago}")
    required = _candidate(db_session, catalogue, key=f"required-{days_ago}")
    db_session.add(entity)
    db_session.flush()
    claim = DiscoveryClaim(
        discovery_entity_id=entity.id,
        kind=DiscoveryClaimKind.METADATA,
        payload={},
        payload_fingerprint=f"fp-{days_ago}",
    )
    mention = _mention(db_session, parent, catalogue, field=f"details[{days_ago}]")
    edge = DiscoveryCandidateEdge(
        parent_candidate_id=parent.id,
        required_candidate_id=required.id,
        catalogue_service_id=catalogue.id,
        excerpt="Bitte mitbringen",
        basis=DiscoveryEdgeBasis.EXPLICIT,
        extractor="pvog_payload",
        extractor_version="1",
    )
    db_session.add_all([claim, edge])
    db_session.flush()
    for row in (claim, mention, edge):
        row.created_at = NOW - timedelta(days=days_ago)
    db_session.flush()


def _count(db_session: Session, model: type[Base]) -> int:
    """Return the number of rows of ``model``."""
    return int(db_session.scalar(select(func.count()).select_from(model)) or 0)


def _row_counts(db_session: Session) -> tuple[int, int, int]:
    """Return the number of claim, mention and edge rows."""
    return (
        _count(db_session, DiscoveryClaim),
        _count(db_session, DiscoveryCandidateMention),
        _count(db_session, DiscoveryCandidateEdge),
    )


def test_retention_with_no_window_deletes_nothing(db_session: Session) -> None:
    """retention windows · with every window unset, the prune deletes no claim, mention or edge row."""
    _seed_rows(db_session, days_ago=400)
    service = DiscoveryRetentionService(DiscoveryRepository(db_session), retention=WINDOW, windows=RetentionWindows())

    service.prune(now=NOW)

    assert _row_counts(db_session) == (1, 1, 1)


def test_retention_window_deletes_rows_older_than_window_only(db_session: Session) -> None:
    """retention windows · with a window set, claim, mention and edge rows older than it go and younger rows stay."""
    _seed_rows(db_session, days_ago=400)
    _seed_rows(db_session, days_ago=1)
    year = timedelta(days=365)
    windows = RetentionWindows(claims=year, mentions=year, edges=year)
    service = DiscoveryRetentionService(DiscoveryRepository(db_session), retention=WINDOW, windows=windows)

    service.prune(now=NOW)

    assert _row_counts(db_session) == (1, 1, 1)
