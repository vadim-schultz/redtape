"""Static content backfills: one resumable walk per moved column, and one verify over every pointer (S9)."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext

import pytest
from app.db import engine as db_engine
from app.features.discovery.services.database_headroom import DatabaseSoftLimitError
from app.models.discovery import CatalogueService, DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import ResolutionDecision, ResolutionOutcome
from app.models.search import CandidateSearchText
from app.shared.object_store import InMemoryObjectStore, ObjectStoreQuotaError
from app.shared.static_content import StaticContentStore, content_sha256
from scripts.backfill_common import (
    ColumnSource,
    Headroom,
    StopReason,
    WalkOptions,
    format_walk,
    pending_count,
    pending_ids,
    run_cli,
    walk_source,
)
from scripts.backfill_search import main as search_main
from scripts.backfill_snapshot_translations import main as snapshot_main
from scripts.backfill_static_catalogue import DESCRIPTION_SOURCE, RAW_SOURCE
from scripts.backfill_static_claims import SOURCE as CLAIM_SOURCE
from scripts.backfill_static_documents import NOTES_SOURCE
from scripts.backfill_translations import main as translations_main
from scripts.upgrade_tail_translations import main as upgrade_main
from scripts.verify_static_content import ALL_SOURCES, all_ok, verify_all, verify_source
from sqlalchemy import event, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from features.resolution.repositories.support import make_run
from search_support import make_candidate, make_mention, search_service
from snapshot_machine_support import add_snapshot
from translation_support import stored_row


class OpenHeadroom:
    """Room for every write."""

    def ensure_room(self) -> None:
        """Never raise."""


class FullAfter:
    """Has room for ``batches`` checks, then reports the database at its soft limit."""

    def __init__(self, batches: int) -> None:
        """Allow ``batches`` checks before the limit."""
        self.left = batches

    def ensure_room(self) -> None:
        """Raise once the allowed checks are used up."""
        if self.left <= 0:
            raise DatabaseSoftLimitError("database_soft_limit")
        self.left -= 1


class ScriptedStore(InMemoryObjectStore):
    """Counts the puts that reach it; after ``allowed`` puts it refuses the rest, as the monthly R2 cap does."""

    def __init__(self, allowed: int | None = None) -> None:
        """Start empty; ``allowed`` is the number of puts accepted, or ``None`` for no cap."""
        super().__init__()
        self.allowed = allowed
        self.puts = 0

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store the object, or raise the quota error and store nothing once the cap is reached."""
        if self.allowed is not None and self.puts >= self.allowed:
            raise ObjectStoreQuotaError("monthly object store cap reached")
        self.puts += 1
        super().put(key, data, content_type)


def _catalogue_rows(session: Session, count: int) -> list[CatalogueService]:
    """Add ``count`` catalogue rows with a source record and no pointer, sorted by id."""
    rows = [_catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}") for _ in range(count)]
    return sorted(rows, key=lambda row: row.id)


def _raw_key(session: Session, row_id: uuid.UUID) -> str | None:
    """Return the raw payload key of ``row_id`` as the database holds it now."""
    return session.scalar(select(CatalogueService.raw_payload_storage_key).where(CatalogueService.id == row_id))


def _seed_raw(session: Session) -> None:
    """Add one catalogue row that has a source record and no pointer."""
    _catalogue_rows(session, 1)


def _seed_description(session: Session) -> None:
    """Add one catalogue row that has a source description and no pointer."""
    row = _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    row.description_i18n = {"de": "Beschreibung"}
    session.flush()


def _seed_claim(session: Session) -> None:
    """Add one metadata claim whose payload sits in the row and whose pointer is empty."""
    catalogue = _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    entity = DiscoveryEntity(catalogue_service_id=catalogue.id, canonical_url="https://example.test/leistung")
    session.add(entity)
    session.flush()
    session.add(
        DiscoveryClaim(
            discovery_entity_id=entity.id,
            kind=DiscoveryClaimKind.METADATA,
            payload={"kurztext": "Kurztext"},
            payload_fingerprint="a" * 64,
        )
    )
    session.flush()


def _seed_decision(session: Session) -> None:
    """Add one resolution decision whose evidence sits in the row and whose pointer is empty."""
    candidate = make_candidate(session, title="Geburtsurkunde")
    session.add(
        ResolutionDecision(
            run_id=make_run(session).id,
            candidate_id=candidate.id,
            outcome=ResolutionOutcome.CREATED,
            raw_score=1.0,
            confidence=1.0,
            evidence={"method": "singleton"},
            adjudication={"verdict": "new"},
        )
    )
    session.flush()


def _seed_search_text(session: Session) -> None:
    """Add one candidate whose search text row has its pointer cleared, as rows written before S5 look."""
    candidate = make_candidate(session, title="Kindergeldantrag")
    search_service(session).refresh(candidate.id)
    for text_row in session.scalars(
        select(CandidateSearchText).where(CandidateSearchText.candidate_id == candidate.id)
    ):
        text_row.text_storage_key = None
        text_row.text_content_sha256 = None
        text_row.text_size_bytes = None
    session.flush()


def _seed_excerpts(session: Session) -> None:
    """Add one candidate with one mention and no bundle pointer."""
    candidate = make_candidate(session, title="Antrag")
    make_mention(session, candidate, "Bitte Ausweis mitbringen", score=0.7)
    candidate.excerpt_bundle_storage_key = candidate.excerpt_bundle_sha256 = candidate.excerpt_bundle_size_bytes = None
    session.flush()


def _jurisdiction(session: Session) -> Jurisdiction:
    """Add a fresh country."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    session.add(row)
    session.flush()
    return row


def _document(session: Session, jurisdiction: Jurisdiction, slug: str) -> Document:
    """Add a document whose description sits in the row and whose pointer is empty."""
    row = Document(
        jurisdiction_id=jurisdiction.id,
        slug=slug,
        title_i18n={"de": slug.title()},
        description_i18n={"de": "Beschreibung"},
    )
    session.add(row)
    session.flush()
    return row


def _seed_document(session: Session) -> None:
    """Add one document with a description and no pointer."""
    _document(session, _jurisdiction(session), f"dokument-{uuid.uuid4().hex[:6]}")


def _seed_notes(session: Session) -> None:
    """Add one requirement whose notes sit in the row and whose pointer is empty."""
    jurisdiction = _jurisdiction(session)
    parent = _document(session, jurisdiction, f"antrag-{uuid.uuid4().hex[:6]}")
    required = _document(session, jurisdiction, f"nachweis-{uuid.uuid4().hex[:6]}")
    session.add(
        DocumentRequirement(
            parent_document_id=parent.id,
            required_document_id=required.id,
            jurisdiction_id=jurisdiction.id,
            source="community",
            notes_i18n={"de": "Bitte vorab einreichen."},
        )
    )
    session.flush()


SEEDERS: dict[str, Callable[[Session], None]] = {
    "catalogue_service.raw_payload": _seed_raw,
    "catalogue_service.description": _seed_description,
    "discovery_claim.payload": _seed_claim,
    "resolution_decision.evidence": _seed_decision,
    "candidate_search_text.text": _seed_search_text,
    "discovery_document_candidate.excerpt_bundle": _seed_excerpts,
    "document.description": _seed_document,
    "document_requirement.notes": _seed_notes,
}


def test_backfill_dry_run_counts_rows_and_writes_nothing(db_session: Session) -> None:
    """Happy path: a dry run reports the pending rows, and neither the store nor the database changes."""
    rows = _catalogue_rows(db_session, 2)
    store = ScriptedStore()

    report = walk_source(db_session, RAW_SOURCE, store, WalkOptions(dry_run=True), OpenHeadroom())

    assert report.pending == 2
    assert (store.puts, store.stored_keys()) == (0, [])
    assert [_raw_key(db_session, row.id) for row in rows] == [None, None]


def test_backfill_writes_blob_and_pointer_and_resumes_after(db_session: Session) -> None:
    """Happy path: a real run writes one blob and one pointer per row, and ``--after`` starts after the given id."""
    first, second = _catalogue_rows(db_session, 2)
    store = ScriptedStore()

    resumed = walk_source(db_session, RAW_SOURCE, store, WalkOptions(after=first.id), OpenHeadroom())

    assert (resumed.processed, resumed.last_id) == (1, second.id)
    assert _raw_key(db_session, first.id) is None
    key = _raw_key(db_session, second.id)
    assert key is not None and store.exists(key)
    assert content_sha256(store.get(key)) == db_session.scalar(
        select(CatalogueService.raw_payload_sha256).where(CatalogueService.id == second.id)
    )
    rest = walk_source(db_session, RAW_SOURCE, store, WalkOptions(), OpenHeadroom())
    assert (rest.processed, store.puts) == (1, 2)


def test_backfill_rerun_changes_nothing(db_session: Session) -> None:
    """Negative path: a second run writes no blob and updates no pointer."""
    _catalogue_rows(db_session, 2)
    store = ScriptedStore()
    first = walk_source(db_session, RAW_SOURCE, store, WalkOptions(), OpenHeadroom())
    puts_after_first = store.puts
    assert (first.processed, puts_after_first) == (2, 2)

    second = walk_source(db_session, RAW_SOURCE, store, WalkOptions(), OpenHeadroom())

    assert (second.processed, store.puts) == (0, puts_after_first)


def test_json_null_description_is_not_pending(db_session: Session) -> None:
    """Negative path: a description stored as JSON null has nothing to back up, so the row is not pending and no put runs."""
    row = _catalogue_rows(db_session, 1)[0]
    row.description_i18n = {"de": "Beschreibung"}
    db_session.flush()
    row.description_i18n = None
    db_session.flush()
    store = ScriptedStore()

    report = walk_source(db_session, DESCRIPTION_SOURCE, store, WalkOptions(), OpenHeadroom())

    assert (report.processed, store.puts, pending_count(db_session, DESCRIPTION_SOURCE)) == (0, 0, 0)


def test_json_null_claim_pointer_is_still_backfilled(db_session: Session) -> None:
    """Happy path: a metadata claim whose pointer is stored as JSON null is a missing pointer, and the backfill fills it."""
    catalogue = _catalogue(db_session, external_id=f"svc-{uuid.uuid4().hex[:8]}")
    entity = DiscoveryEntity(catalogue_service_id=catalogue.id, canonical_url="https://example.test/null")
    db_session.add(entity)
    db_session.flush()
    db_session.add(
        DiscoveryClaim(
            discovery_entity_id=entity.id,
            kind=DiscoveryClaimKind.METADATA,
            payload={"kurztext": "Kurztext"},
            payload_fingerprint="b" * 64,
            payload_pointer=None,
        )
    )
    db_session.flush()
    store = ScriptedStore()

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions(), OpenHeadroom())

    assert (report.processed, store.puts) == (1, 1)


def test_json_null_notes_are_not_pending(db_session: Session) -> None:
    """Negative path: requirement notes stored as JSON null are not pending, and no put runs."""
    _seed_notes(db_session)
    requirement = db_session.scalars(select(DocumentRequirement)).one()
    requirement.notes_i18n = {"de": "Bitte vorab einreichen."}
    db_session.flush()
    requirement.notes_i18n = None
    db_session.flush()
    store = ScriptedStore()

    report = walk_source(db_session, NOTES_SOURCE, store, WalkOptions(), OpenHeadroom())

    assert (report.processed, store.puts, pending_count(db_session, NOTES_SOURCE)) == (0, 0, 0)


@pytest.mark.parametrize("cause", ["soft_limit", "r2_cap"])
def test_backfill_stops_cleanly_at_soft_limit_or_r2_cap(db_session: Session, cause: str) -> None:
    """Negative path: at the soft limit or an R2 cap the run stops, reports the last id and leaves no half-written row."""
    first, second = _catalogue_rows(db_session, 2)
    if cause == "soft_limit":
        store, headroom, expected = ScriptedStore(), FullAfter(1), StopReason.DB_LIMIT
    else:
        store, headroom, expected = ScriptedStore(allowed=1), OpenHeadroom(), StopReason.STORE_UNAVAILABLE

    report = walk_source(db_session, RAW_SOURCE, store, WalkOptions(batch_size=1), headroom)

    assert (report.stopped, report.processed, report.last_id) == (expected, 1, first.id)
    assert str(first.id) in format_walk(report, dry_run=False)
    assert _raw_key(db_session, second.id) is None
    assert store.stored_keys() == [_raw_key(db_session, first.id)]


def _run_cli_over_raw_column(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    *,
    argv: list[str],
    store: InMemoryObjectStore,
    headroom: Headroom,
) -> int:
    """Run the script entry point over the raw column, on the test session, store and headroom given."""
    monkeypatch.setattr("scripts.backfill_common.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.ledger_object_store", lambda _session: store)
    monkeypatch.setattr("scripts.backfill_common.db_headroom", headroom)
    return run_cli(argv, "test backfill", (RAW_SOURCE,))


@pytest.mark.parametrize("argv", [[], ["--dry-run"]], ids=["real_run", "dry_run"])
def test_backfill_cli_exits_zero_when_every_walk_finishes(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Happy path: a real run or a dry run that finishes every walk exits 0."""
    _catalogue_rows(db_session, 2)

    status = _run_cli_over_raw_column(
        monkeypatch, db_session, argv=argv, store=ScriptedStore(), headroom=OpenHeadroom()
    )

    assert status == 0


@pytest.mark.parametrize("cause", ["soft_limit", "r2_cap"])
def test_backfill_cli_exits_two_when_a_walk_stops_early(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], cause: str
) -> None:
    """Negative path: a run that stops on the soft limit or the R2 cap exits 2 and still prints its ``stopped=`` line."""
    _catalogue_rows(db_session, 2)
    if cause == "soft_limit":
        store, headroom, expected = ScriptedStore(), FullAfter(1), StopReason.DB_LIMIT
    else:
        store, headroom, expected = ScriptedStore(allowed=1), OpenHeadroom(), StopReason.STORE_UNAVAILABLE

    status = _run_cli_over_raw_column(
        monkeypatch, db_session, argv=["--batch-size", "1"], store=store, headroom=headroom
    )

    assert status == 2
    assert f"stopped={expected.value}" in capsys.readouterr().out


def _seed_candidate(session: Session) -> None:
    """Add one candidate, so the search and translation backfills have a batch to work on."""
    make_candidate(session)


def _seed_locale_translation(session: Session) -> None:
    """Add one stored English translation index row, so the locale backfill has a batch to read."""
    stored_row(session, make_candidate(session), "en", "h" * 64)


def _seed_snapshot_page(session: Session) -> None:
    """Add one procedure page with a latest snapshot, so the snapshot backfill has a batch to queue."""
    add_snapshot(session, _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}"))


def _seed_nothing(session: Session) -> None:
    """Add no rows: the upgrade sweep checks the database headroom before it reads any row."""


SCRIPT_ENTRIES = [
    pytest.param(search_main, (), "_object_store", _seed_candidate, id="backfill_search"),
    pytest.param(
        search_main, ("--locale", "en"), "_object_store", _seed_locale_translation, id="backfill_search_locale"
    ),
    pytest.param(translations_main, (), "require_object_store", _seed_candidate, id="backfill_translations"),
    pytest.param(snapshot_main, (), None, _seed_snapshot_page, id="backfill_snapshot_translations"),
    pytest.param(upgrade_main, (), "require_object_store", _seed_nothing, id="upgrade_tail_translations"),
]


def _wire_script(
    monkeypatch: pytest.MonkeyPatch,
    main: Callable[[Sequence[str] | None], int],
    session: Session,
    headroom: Headroom,
    store_getter: str | None,
    store: InMemoryObjectStore,
) -> None:
    """Point one backfill entry point at the test session, the headroom and, when it reads one, the object store."""
    module = main.__module__
    monkeypatch.setattr(f"{module}.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr(f"{module}.db_headroom", headroom)
    if store_getter is not None:
        monkeypatch.setattr(f"{module}.{store_getter}", lambda *_args: store)


@pytest.mark.parametrize(("main", "argv", "store_getter", "seed"), SCRIPT_ENTRIES)
def test_each_backfill_script_exits_zero_when_it_finishes(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    main: Callable[[Sequence[str] | None], int],
    argv: tuple[str, ...],
    store_getter: str | None,
    seed: Callable[[Session], None],
) -> None:
    """Happy path: each backfill script exits 0 and prints ``stopped=finished`` when its run finishes."""
    seed(db_session)
    _wire_script(monkeypatch, main, db_session, OpenHeadroom(), store_getter, InMemoryObjectStore())

    status = main(list(argv))

    assert status == 0
    assert "stopped=finished" in capsys.readouterr().out


@pytest.mark.parametrize(("main", "argv", "store_getter", "seed"), SCRIPT_ENTRIES)
def test_each_backfill_script_exits_two_when_it_stops_early(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    main: Callable[[Sequence[str] | None], int],
    argv: tuple[str, ...],
    store_getter: str | None,
    seed: Callable[[Session], None],
) -> None:
    """Negative path: a run that reaches the database soft limit exits 2 and prints its ``stopped=`` reason."""
    seed(db_session)
    _wire_script(monkeypatch, main, db_session, FullAfter(0), store_getter, InMemoryObjectStore())

    status = main(list(argv))

    assert status == 2
    assert f"stopped={StopReason.DB_LIMIT.value}" in capsys.readouterr().out


@pytest.mark.parametrize("source", ALL_SOURCES, ids=lambda source: source.name)
def test_each_moved_column_backfills_to_pointers_that_resolve(
    db_session: Session, in_memory_object_store: InMemoryObjectStore, source: ColumnSource
) -> None:
    """Happy path: each moved column's backfill writes pointers that the verify command resolves."""
    SEEDERS[source.name](db_session)

    report = walk_source(db_session, source, in_memory_object_store, WalkOptions(), OpenHeadroom())
    check = verify_source(db_session, in_memory_object_store, source)

    assert (report.processed >= 1, report.stopped, pending_count(db_session, source)) == (True, StopReason.FINISHED, 0)
    assert check.pointers >= 1 and check.ok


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


@pytest.mark.parametrize("source", ALL_SOURCES, ids=lambda source: source.name)
def test_writer_leaves_a_pointer_that_landed_after_selection(db_session: Session, source: ColumnSource) -> None:
    """Negative path: a row that gains its pointer after the walk selected it is not written again, and makes no put."""
    SEEDERS[source.name](db_session)
    store = ScriptedStore()
    selected = pending_ids(db_session, source, None, 10)
    walk_source(db_session, source, store, WalkOptions(), OpenHeadroom())
    puts_before = store.puts

    for row_id in selected:
        source.writer(db_session, StaticContentStore(store), row_id)

    assert store.puts == puts_before


def test_writer_locks_its_row_before_it_reads_it(db_session: Session) -> None:
    """Negative path: the writer reads its row under a row lock, so a live writer cannot change the row mid-batch."""
    row_id = _catalogue_rows(db_session, 1)[0].id
    with _captured_sql() as statements:
        RAW_SOURCE.writer(db_session, StaticContentStore(ScriptedStore()), row_id)

    assert any("FOR UPDATE" in statement for statement in statements)


def test_verify_passes_when_every_pointer_resolves(
    db_session: Session, in_memory_object_store: InMemoryObjectStore
) -> None:
    """Happy path: after the backfills, verify counts the pointers and passes."""
    _catalogue_rows(db_session, 2)
    walk_source(db_session, RAW_SOURCE, in_memory_object_store, WalkOptions(), OpenHeadroom())

    checks = verify_all(db_session, in_memory_object_store, ALL_SOURCES)

    assert sum(check.pointers for check in checks) == 2
    assert all_ok(checks)


def test_verify_fails_on_pointer_without_blob(db_session: Session, in_memory_object_store: InMemoryObjectStore) -> None:
    """Negative path: a pointer whose blob is gone makes verify fail and names the missing blob."""
    first, _ = _catalogue_rows(db_session, 2)
    walk_source(db_session, RAW_SOURCE, in_memory_object_store, WalkOptions(), OpenHeadroom())
    key = _raw_key(db_session, first.id)
    assert key is not None
    in_memory_object_store.delete(key)

    checks = verify_all(db_session, in_memory_object_store, ALL_SOURCES)

    assert not all_ok(checks)
    assert sum(check.missing for check in checks) == 1
