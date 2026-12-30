"""What the backfill scripts share: the stop reasons, the pointer columns, the refusal and the resumable row walk."""

from __future__ import annotations

import argparse
import enum
import sys
import uuid
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from app.db import SessionLocal
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from app.shared.object_store.provider import get_object_store
from app.shared.static_content import StaticContentStore
from sqlalchemy import Select, distinct, false, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.elements import ColumnElement

DEFAULT_BATCH_SIZE = 200
EXIT_FINISHED = 0
"""Exit status of a run whose walks all finished."""
EXIT_STOPPED = 2
"""Exit status of a run in which a walk stopped early: the row limit or the store unavailable."""
EXIT_REFUSED = 3
"""Exit status of a run refused before any write: a source whose inline column the S14 contract dropped."""


class StaticSourceDroppedError(RuntimeError):
    """The inline column of a moved source is dropped by the S14 contract, so no blob can be seeded from it."""

    def __init__(self, source: str) -> None:
        """Name the dropped source in the message."""
        super().__init__(f"{source}: the inline column is dropped by S14; the backfill refuses and writes nothing")
        self.source = source


class StopReason(enum.StrEnum):
    """Why a run ended."""

    FINISHED = "finished"
    LIMIT = "limit"
    STORE_UNAVAILABLE = "object_store_unavailable"


RowWriter = Callable[[Session, StaticContentStore, uuid.UUID], None]
"""Writes the blob and then the pointer of one row; it runs inside the walk's batch."""


@dataclass(frozen=True, slots=True)
class PointerColumns:
    """The columns of one pointer: the storage key and the SHA-256 of the blob."""

    storage_key: InstrumentedAttribute[str | None] | ColumnElement[str | None]
    sha256: InstrumentedAttribute[str | None] | ColumnElement[str | None]


@dataclass(frozen=True, slots=True)
class ColumnSource:
    """One moved column: the rows that still lack its pointer, the id that pages them, its pointer and its writer.

    A dropped source has no inline column left: no row is pending, and every walk over it refuses.
    """

    name: str
    id_column: InstrumentedAttribute[uuid.UUID] | ColumnElement[uuid.UUID]
    pending: ColumnElement[bool]
    pointer: PointerColumns
    writer: RowWriter
    dropped: bool = False


def _refuse_write(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Refuse to write a row of a dropped source: its inline value no longer exists to back up."""
    raise StaticSourceDroppedError("a row writer of a dropped source")


def dropped_source(
    name: str, id_column: InstrumentedAttribute[uuid.UUID] | ColumnElement[uuid.UUID], pointer: PointerColumns
) -> ColumnSource:
    """Return the source of a moved column whose inline column the S14 contract dropped.

    The source keeps its pointer, so verify still resolves the pointers, and it reports no pending row.
    """
    return ColumnSource(
        name=name, id_column=id_column, pending=false(), pointer=pointer, writer=_refuse_write, dropped=True
    )


@dataclass(frozen=True, slots=True)
class WalkOptions:
    """Where to resume, how many rows to commit at once, whether to count instead of write, and the row limit."""

    after: uuid.UUID | None = None
    batch_size: int = DEFAULT_BATCH_SIZE
    dry_run: bool = False
    limit: int | None = None

    def batch_cap(self, processed: int) -> int:
        """Return how many rows the next batch may take: the batch size, or fewer near the limit."""
        if self.limit is None:
            return self.batch_size
        return min(self.batch_size, self.limit - processed)

    def reaches_limit(self, processed: int) -> bool:
        """Return whether ``processed`` rows have reached the limit."""
        return self.limit is not None and processed >= self.limit


@dataclass(slots=True)
class WalkReport:
    """Counts of one source's run, where it stopped and the last id it committed."""

    name: str
    pending: int = 0
    processed: int = 0
    last_id: uuid.UUID | None = None
    stopped: StopReason = StopReason.FINISHED


def _pending_rows(source: ColumnSource) -> Select[tuple[uuid.UUID]]:
    """Return the statement that selects the id of each pending row of ``source``."""
    return select(source.id_column).where(source.pending)


def pending_count(session: Session, source: ColumnSource) -> int:
    """Return how many distinct rows of ``source`` still lack a pointer."""
    return int(session.scalar(select(func.count(distinct(source.id_column))).where(source.pending)) or 0)


def pending_ids(session: Session, source: ColumnSource, after: uuid.UUID | None, limit: int) -> list[uuid.UUID]:
    """Return up to ``limit`` ids of pending rows of ``source`` after ``after``, ascending and without repeats."""
    stmt = _pending_rows(source)
    if after is not None:
        stmt = stmt.where(source.id_column > after)
    return list(session.scalars(stmt.distinct().order_by(source.id_column).limit(limit)))


def walk_source(
    session: Session,
    source: ColumnSource,
    store: ObjectStore | None,
    options: WalkOptions,
) -> WalkReport:
    """Write the blob and pointer of each pending row of ``source`` after ``options.after``, one batch at a time.

    A dropped source raises :class:`StaticSourceDroppedError` before any count or write.
    """
    if source.dropped:
        raise StaticSourceDroppedError(source.name)
    if options.dry_run:
        return WalkReport(source.name, pending=pending_count(session, source), last_id=options.after)
    walk = _Walk(session, source, StaticContentStore(store))
    report = WalkReport(source.name, last_id=options.after)
    while ids := pending_ids(session, source, report.last_id, options.batch_cap(report.processed)):
        if (stop := _commit_batch(walk, ids)) is not None:
            report.stopped = stop
            break
        report.processed += len(ids)
        report.last_id = ids[-1]
        if options.reaches_limit(report.processed):
            report.stopped = StopReason.LIMIT
            break
    return report


@dataclass(frozen=True, slots=True)
class _Walk:
    """One source's walk in progress: the session it writes through, its source and its blob store."""

    session: Session
    source: ColumnSource
    blobs: StaticContentStore


def _commit_batch(walk: _Walk, ids: Sequence[uuid.UUID]) -> StopReason | None:
    """Write and commit one batch; on a refused store roll the batch back and return why the walk stops."""
    try:
        for row_id in ids:
            walk.source.writer(walk.session, walk.blobs, row_id)
        walk.session.commit()
    except ObjectStoreUnavailableError:
        walk.session.rollback()
        return StopReason.STORE_UNAVAILABLE
    return None


def format_walk(report: WalkReport, *, dry_run: bool) -> str:
    """Return one line for ``report``: the pending count of a dry run, or what a real run wrote and where it stopped."""
    if dry_run:
        return f"{report.name} pending={report.pending}"
    return (
        f"{report.name} processed={report.processed} stopped={report.stopped.value} "
        f"last_id={report.last_id}; resume with --after {report.last_id}"
    )


def _positive_int(text: str) -> int:
    """Parse a count option; raise :class:`argparse.ArgumentTypeError` below one."""
    size = int(text)
    if size < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {size}")
    return size


def parse_options(argv: Sequence[str] | None, description: str) -> WalkOptions:
    """Return the walk options of the command line: ``--after``, ``--batch-size``, ``--limit`` and ``--dry-run``."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--after", type=uuid.UUID, default=None, help="resume after this row id")
    parser.add_argument("--batch-size", type=_positive_int, default=DEFAULT_BATCH_SIZE, help="rows per commit")
    parser.add_argument("--limit", type=_positive_int, default=None, help="stop after this many rows in this run")
    parser.add_argument("--dry-run", action="store_true", help="count the pending rows and write nothing")
    args = parser.parse_args(argv)
    return WalkOptions(after=args.after, batch_size=args.batch_size, dry_run=args.dry_run, limit=args.limit)


def exit_status(stops: Iterable[StopReason]) -> int:
    """Return :data:`EXIT_STOPPED` when any run stopped before it finished, else :data:`EXIT_FINISHED`."""
    if all(stop is StopReason.FINISHED for stop in stops):
        return EXIT_FINISHED
    return EXIT_STOPPED


def _walk_and_print(session: Session, sources: Sequence[ColumnSource], options: WalkOptions) -> list[WalkReport]:
    """Walk each source in order, print its line as soon as it ends, and return the reports."""
    store = None if options.dry_run else get_object_store()
    reports: list[WalkReport] = []
    for source in sources:
        report = walk_source(session, source, store, options)
        print(format_walk(report, dry_run=options.dry_run))
        reports.append(report)
    return reports


def refuse_dropped(sources: Iterable[ColumnSource]) -> None:
    """Raise :class:`StaticSourceDroppedError` for the first dropped source, before any walk opens a session."""
    for source in sources:
        if source.dropped:
            raise StaticSourceDroppedError(source.name)


def run_cli(argv: Sequence[str] | None, description: str, sources: Sequence[ColumnSource]) -> int:
    """Walk each source of one script in order, print one line per source, and return the exit status.

    The status is :data:`EXIT_STOPPED` when any walk stopped early, so a scheduler sees the stop
    without reading the ``stopped=`` field. A script with a dropped source is refused before it opens
    a session, so a dry run refuses too: the status is :data:`EXIT_REFUSED` and the reason goes to stderr.
    """
    options = parse_options(argv, description)
    try:
        refuse_dropped(sources)
    except StaticSourceDroppedError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    with SessionLocal() as session:
        reports = _walk_and_print(session, sources, options)
    return exit_status(report.stopped for report in reports)
