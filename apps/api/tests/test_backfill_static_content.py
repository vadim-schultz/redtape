"""Static content backfills: one resumable walk per live moved column, a refusal per dropped one, and one verify over every pointer (S9, D-42)."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext

import pytest
from app.db import engine as db_engine
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind, DiscoveryEntity
from app.models.document import Document, DocumentRequirement
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.resolution import ResolutionDecision, ResolutionOutcome
from app.models.search import CandidateSearchText
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from app.shared.static_content import StaticContentStore, content_sha256
from scripts.backfill_common import (
    EXIT_REFUSED,
    ColumnSource,
    StaticSourceDroppedError,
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
from scripts.backfill_static_catalogue import main as catalogue_main
from scripts.backfill_static_claims import SOURCE as CLAIM_SOURCE
from scripts.backfill_static_documents import main as documents_main
from scripts.backfill_static_excerpts import main as excerpts_main
from scripts.backfill_static_resolution import main as resolution_main
from scripts.backfill_static_search import main as static_search_main
from scripts.backfill_translations import main as translations_main
from scripts.verify_static_content import ALL_SOURCES, all_ok, verify_all, verify_source
from sqlalchemy import event, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from backfill_claim_support import add_metadata_claim, add_metadata_claims, claim_storage_key
from discovery_support import _catalogue
from features.resolution.repositories.support import make_run
from search_support import make_candidate, search_service
from snapshot_machine_support import add_snapshot
from translation_support import stored_row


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
            raise ObjectStoreUnavailableError("object store refused the call")
        self.puts += 1
        super().put(key, data, content_type)


def _seed_claim(session: Session) -> None:
    """Add one metadata claim with a payload and no pointer."""
    add_metadata_claim(session)


def _seed_catalogue_row(session: Session) -> None:
    """Add one catalogue row with no pointer; its inline columns are dropped, so only the row remains."""
    _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}")


def _seed_candidate(session: Session) -> None:
    """Add one candidate, so the search, translation and excerpt backfills have a row to refuse or walk."""
    make_candidate(session, title="Antrag")


def _seed_decision(session: Session) -> None:
    """Add one resolution decision with no pointer; its inline evidence and verdict columns are dropped."""
    candidate = make_candidate(session, title="Geburtsurkunde")
    session.add(
        ResolutionDecision(
            run_id=make_run(session).id,
            candidate_id=candidate.id,
            outcome=ResolutionOutcome.CREATED,
            raw_score=1.0,
            confidence=1.0,
        )
    )
    session.flush()


def _seed_search_text(session: Session) -> None:
    """Add one candidate whose search text rows have their pointers cleared, as rows written before S5 look."""
    candidate = make_candidate(session, title="Kindergeldantrag")
    search_service(session).refresh(candidate.id)
    for text_row in session.scalars(
        select(CandidateSearchText).where(CandidateSearchText.candidate_id == candidate.id)
    ):
        text_row.text_storage_key = None
        text_row.text_content_sha256 = None
        text_row.text_size_bytes = None
    session.flush()


def _jurisdiction(session: Session) -> Jurisdiction:
    """Add a fresh country."""
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    session.add(row)
    session.flush()
    return row


def _document(session: Session, jurisdiction: Jurisdiction, slug: str) -> Document:
    """Add a document with no description pointer; its inline description column is dropped."""
    row = Document(jurisdiction_id=jurisdiction.id, slug=slug, title_i18n={"de": slug.title()})
    session.add(row)
    session.flush()
    return row


def _seed_document(session: Session) -> None:
    """Add one document with no pointer."""
    _document(session, _jurisdiction(session), f"dokument-{uuid.uuid4().hex[:6]}")


def _seed_notes(session: Session) -> None:
    """Add one requirement with no notes pointer; its inline notes column is dropped."""
    jurisdiction = _jurisdiction(session)
    parent = _document(session, jurisdiction, f"antrag-{uuid.uuid4().hex[:6]}")
    required = _document(session, jurisdiction, f"nachweis-{uuid.uuid4().hex[:6]}")
    session.add(
        DocumentRequirement(
            parent_document_id=parent.id,
            required_document_id=required.id,
            jurisdiction_id=jurisdiction.id,
            source="community",
        )
    )
    session.flush()


SEEDERS: dict[str, Callable[[Session], None]] = {
    "catalogue_service.raw_payload": _seed_catalogue_row,
    "catalogue_service.description": _seed_catalogue_row,
    "discovery_claim.payload": _seed_claim,
    "resolution_decision.evidence": _seed_decision,
    "candidate_search_text.text": _seed_search_text,
    "discovery_document_candidate.excerpt_bundle": _seed_candidate,
    "document.description": _seed_document,
    "document_requirement.notes": _seed_notes,
}
LIVE_SOURCES = tuple(source for source in ALL_SOURCES if not source.dropped)
DROPPED_SOURCES = tuple(source for source in ALL_SOURCES if source.dropped)


def test_only_the_claim_payload_is_a_live_moved_column() -> None:
    """Happy path: S14 keeps ``discovery_claim.payload`` (D-41), and every other moved column is a dropped source."""
    assert [source.name for source in LIVE_SOURCES] == ["discovery_claim.payload"]
    assert len(DROPPED_SOURCES) == 7


def test_backfill_dry_run_counts_rows_and_writes_nothing(db_session: Session) -> None:
    """Happy path: a dry run reports the pending rows, and neither the store nor the database changes."""
    claims = add_metadata_claims(db_session, 2)
    store = ScriptedStore()

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions(dry_run=True))

    assert report.pending == 2
    assert (store.puts, store.stored_keys()) == (0, [])
    assert [claim_storage_key(db_session, claim.id) for claim in claims] == [None, None]


def test_backfill_writes_blob_and_pointer_and_resumes_after(db_session: Session) -> None:
    """Happy path: a real run writes one blob and one pointer per row, and ``--after`` starts after the given id."""
    first, second = add_metadata_claims(db_session, 2)
    store = ScriptedStore()

    resumed = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions(after=first.id))

    assert (resumed.processed, resumed.last_id) == (1, second.id)
    assert claim_storage_key(db_session, first.id) is None
    key = claim_storage_key(db_session, second.id)
    assert key is not None and store.exists(key)
    assert content_sha256(store.get(key)) == db_session.scalar(
        select(DiscoveryClaim.payload_pointer["content_sha256"].as_string()).where(DiscoveryClaim.id == second.id)
    )
    rest = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())
    assert (rest.processed, store.puts) == (1, 2)


def test_backfill_rerun_changes_nothing(db_session: Session) -> None:
    """Negative path: a second run writes no blob and updates no pointer."""
    add_metadata_claims(db_session, 2)
    store = ScriptedStore()
    first = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())
    puts_after_first = store.puts
    assert (first.processed, puts_after_first) == (2, 2)

    second = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())

    assert (second.processed, store.puts) == (0, puts_after_first)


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

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())

    assert (report.processed, store.puts) == (1, 1)


def test_backfill_stops_cleanly_at_the_r2_cap(db_session: Session) -> None:
    """Negative path: at an R2 cap the run stops, reports the last id and leaves no half-written row."""
    first, second = add_metadata_claims(db_session, 2)
    store = ScriptedStore(allowed=1)

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions(batch_size=1))

    assert (report.stopped, report.processed, report.last_id) == (StopReason.STORE_UNAVAILABLE, 1, first.id)
    assert str(first.id) in format_walk(report, dry_run=False)
    assert claim_storage_key(db_session, second.id) is None
    assert store.stored_keys() == [claim_storage_key(db_session, first.id)]


def _run_cli_over_claims(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    *,
    argv: list[str],
    store: InMemoryObjectStore,
) -> int:
    """Run the script entry point over the claim column, on the test session and the store given."""
    monkeypatch.setattr("scripts.backfill_common.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.get_object_store", lambda: store)
    return run_cli(argv, "test backfill", (CLAIM_SOURCE,))


@pytest.mark.parametrize("argv", [[], ["--dry-run"]], ids=["real_run", "dry_run"])
def test_backfill_cli_exits_zero_when_every_walk_finishes(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Happy path: a real run or a dry run that finishes every walk exits 0."""
    add_metadata_claims(db_session, 2)

    status = _run_cli_over_claims(monkeypatch, db_session, argv=argv, store=ScriptedStore())

    assert status == 0


def test_backfill_cli_exits_two_when_a_walk_stops_early_at_the_r2_cap(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path: a run that stops on the R2 cap exits 2 and still prints its ``stopped=`` line."""
    add_metadata_claims(db_session, 2)

    status = _run_cli_over_claims(monkeypatch, db_session, argv=["--batch-size", "1"], store=ScriptedStore(allowed=1))

    assert status == 2
    assert f"stopped={StopReason.STORE_UNAVAILABLE.value}" in capsys.readouterr().out


def _seed_locale_translation(session: Session) -> None:
    """Add one stored English translation index row, so the locale backfill has a batch to read."""
    stored_row(session, make_candidate(session), "en", "h" * 64)


def _seed_snapshot_page(session: Session) -> None:
    """Add one procedure page with a latest snapshot, so the snapshot backfill has a batch to queue."""
    add_snapshot(session, _catalogue(session, external_id=f"svc-{uuid.uuid4().hex[:8]}"))


SCRIPT_ENTRIES = [
    pytest.param(search_main, (), "get_object_store", _seed_candidate, id="backfill_search"),
    pytest.param(
        search_main, ("--locale", "en"), "get_object_store", _seed_locale_translation, id="backfill_search_locale"
    ),
    pytest.param(translations_main, (), "require_object_store", _seed_candidate, id="backfill_translations"),
    pytest.param(snapshot_main, (), None, _seed_snapshot_page, id="backfill_snapshot_translations"),
]


def _wire_script(
    monkeypatch: pytest.MonkeyPatch,
    main: Callable[[Sequence[str] | None], int],
    session: Session,
    store_getter: str | None,
    store: InMemoryObjectStore,
) -> None:
    """Point one backfill entry point at the test session and, when it reads one, the object store."""
    module = main.__module__
    monkeypatch.setattr(f"{module}.SessionLocal", lambda: nullcontext(session))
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
    _wire_script(monkeypatch, main, db_session, store_getter, InMemoryObjectStore())

    status = main(list(argv))

    assert status == 0
    assert "stopped=finished" in capsys.readouterr().out


@pytest.mark.parametrize("dry_run", [False, True], ids=["real_run", "dry_run"])
@pytest.mark.parametrize("source", DROPPED_SOURCES, ids=lambda source: source.name)
def test_dropped_source_walk_refuses_before_any_count_or_write(
    db_session: Session, source: ColumnSource, dry_run: bool
) -> None:
    """Negative path: a walk over a dropped source raises a typed error that names it, and puts nothing and counts nothing."""
    SEEDERS[source.name](db_session)
    store = ScriptedStore()

    with pytest.raises(StaticSourceDroppedError) as refused:
        walk_source(db_session, source, store, WalkOptions(dry_run=dry_run))

    assert refused.value.source == source.name
    assert (store.puts, store.stored_keys()) == (0, [])


@pytest.mark.parametrize("source", DROPPED_SOURCES, ids=lambda source: source.name)
def test_dropped_source_writer_refuses_a_row(db_session: Session, source: ColumnSource) -> None:
    """Negative path: the writer of a dropped source refuses any row, so no blob or pointer can be written through it."""
    store = ScriptedStore()

    with pytest.raises(StaticSourceDroppedError):
        source.writer(db_session, StaticContentStore(store), uuid.uuid4())

    assert store.puts == 0


DROPPED_SCRIPTS = [
    pytest.param(catalogue_main, "catalogue_service.raw_payload", id="catalogue"),
    pytest.param(documents_main, "document.description", id="documents"),
    pytest.param(resolution_main, "resolution_decision.evidence", id="resolution"),
    pytest.param(static_search_main, "candidate_search_text.text", id="search_text"),
    pytest.param(excerpts_main, "discovery_document_candidate.excerpt_bundle", id="excerpts"),
]


@pytest.mark.parametrize("argv", [[], ["--dry-run"]], ids=["real_run", "dry_run"])
@pytest.mark.parametrize(("main", "source_name"), DROPPED_SCRIPTS)
def test_dropped_script_is_refused_before_it_opens_a_session(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    main: Callable[[Sequence[str] | None], int],
    source_name: str,
    argv: list[str],
) -> None:
    """Negative path: a backfill script over a dropped source exits 3, names the source on stderr, and opens no session or store."""

    def no_session() -> None:
        """Fail the test: a refused run must not open a database session."""
        raise AssertionError("a refused backfill opened a session")

    def no_store() -> None:
        """Fail the test: a refused run must not reach the object store."""
        raise AssertionError("a refused backfill reached the object store")

    monkeypatch.setattr("scripts.backfill_common.SessionLocal", no_session)
    monkeypatch.setattr("scripts.backfill_common.get_object_store", no_store)

    status = main(argv)

    assert status == EXIT_REFUSED
    err = capsys.readouterr().err
    assert "refused:" in err and source_name in err


def test_a_live_source_does_not_run_when_a_dropped_source_is_listed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path: one dropped source in a script refuses the whole script, so the live source writes nothing."""
    store = ScriptedStore()

    def no_session() -> None:
        """Fail the test: the refusal comes before any session."""
        raise AssertionError("a refused backfill opened a session")

    monkeypatch.setattr("scripts.backfill_common.SessionLocal", no_session)
    monkeypatch.setattr("scripts.backfill_common.get_object_store", lambda: store)

    status = run_cli([], "test backfill", (CLAIM_SOURCE, DROPPED_SOURCES[0]))

    assert status == EXIT_REFUSED
    assert DROPPED_SOURCES[0].name in capsys.readouterr().err
    assert store.puts == 0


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


@pytest.mark.parametrize("source", LIVE_SOURCES, ids=lambda source: source.name)
def test_each_live_moved_column_backfills_to_pointers_that_resolve(
    db_session: Session, in_memory_object_store: InMemoryObjectStore, source: ColumnSource
) -> None:
    """Happy path: each live moved column's backfill writes pointers that the verify command resolves."""
    add_metadata_claim(db_session)

    report = walk_source(db_session, source, in_memory_object_store, WalkOptions())
    check = verify_source(db_session, in_memory_object_store, source)

    assert (report.processed >= 1, report.stopped, pending_count(db_session, source)) == (True, StopReason.FINISHED, 0)
    assert check.pointers >= 1 and check.ok


@pytest.mark.parametrize("source", LIVE_SOURCES, ids=lambda source: source.name)
def test_writer_leaves_a_pointer_that_landed_after_selection(db_session: Session, source: ColumnSource) -> None:
    """Negative path: a row that gains its pointer after the walk selected it is not written again, and makes no put."""
    SEEDERS[source.name](db_session)
    store = ScriptedStore()
    selected = pending_ids(db_session, source, None, 10)
    walk_source(db_session, source, store, WalkOptions())
    puts_before = store.puts

    for row_id in selected:
        source.writer(db_session, StaticContentStore(store), row_id)

    assert store.puts == puts_before


def test_writer_locks_its_row_before_it_reads_it(db_session: Session) -> None:
    """Negative path: the writer reads its row under a row lock, so a live writer cannot change the row mid-batch."""
    row_id = add_metadata_claim(db_session).id
    with _captured_sql() as statements:
        CLAIM_SOURCE.writer(db_session, StaticContentStore(ScriptedStore()), row_id)

    assert any("FOR UPDATE" in statement for statement in statements)


def test_verify_passes_when_every_pointer_resolves(
    db_session: Session, in_memory_object_store: InMemoryObjectStore
) -> None:
    """Happy path: after the backfills, verify counts the pointers and passes, and the dropped sources count none."""
    add_metadata_claims(db_session, 2)
    walk_source(db_session, CLAIM_SOURCE, in_memory_object_store, WalkOptions())

    checks = verify_all(db_session, in_memory_object_store, ALL_SOURCES)

    assert sum(check.pointers for check in checks) == 2
    assert all_ok(checks)


def test_verify_fails_on_pointer_without_blob(db_session: Session, in_memory_object_store: InMemoryObjectStore) -> None:
    """Negative path: a pointer whose blob is gone makes verify fail and names the missing blob."""
    first, _ = add_metadata_claims(db_session, 2)
    walk_source(db_session, CLAIM_SOURCE, in_memory_object_store, WalkOptions())
    key = claim_storage_key(db_session, first.id)
    assert key is not None
    in_memory_object_store.delete(key)

    checks = verify_all(db_session, in_memory_object_store, ALL_SOURCES)

    assert not all_ok(checks)
    assert sum(check.missing for check in checks) == 1
