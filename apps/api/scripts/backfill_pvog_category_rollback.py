"""Restore the category fields that one PVOG backfill apply run changed, where they still hold the written values.

A dry run is the default: it counts the rows it would restore and writes nothing. ``--apply`` restores them, keeps every
backup row, and commits once. Each backup row gets one status, so the counts reconcile: backup rows equal restored plus
already restored plus skipped, where skipped is the changed rows plus the unknown rows. The output carries counts only.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from uuid import UUID

from app.db import SessionLocal
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from scripts.pvog_category_backup import (
    BackupEntry,
    RestoreStatus,
    classify_restore,
    load_run_entries,
    locked_fields_of_mention,
    restore_prior,
)


class UnknownRunError(LookupError):
    """Raised when a run id has no backup rows, so the reverse has nothing to restore and changes nothing."""


@dataclass(frozen=True, slots=True)
class RollbackReport:
    """Counts of one reverse run; it names no mention and carries no mention text."""

    applied: bool
    run_id: UUID
    backup_rows: int
    restored_rows: int
    already_restored: int
    skipped_changed: int
    unknown_rows: int


def build_parser() -> argparse.ArgumentParser:
    """Return the operator parser; ``--apply`` is the only flag that enables writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=UUID, required=True, help="the run id that the apply reported")
    parser.add_argument(
        "--apply", action="store_true", help="restore the prior values; without it the run writes nothing"
    )
    return parser


def run_rollback(session: Session, *, run_id: UUID, apply: bool) -> RollbackReport:
    """Classify each backup row of one run, and restore the rows that still hold their written values when ``apply`` is true."""
    connection = session.connection()
    entries = load_run_entries(connection, run_id)
    if not entries:
        raise UnknownRunError(f"no backup rows for run {run_id}")
    decided = [_decide(connection, entry) for entry in entries]
    if apply:
        _write_restores(connection, decided)
        session.commit()
    return _report(apply, run_id, Counter(status for _, status in decided))


def _decide(connection: Connection, entry: BackupEntry) -> tuple[BackupEntry, RestoreStatus]:
    """Return the entry with the status its mention's current fields give it, locking the mention while it reads them."""
    return entry, classify_restore(entry, locked_fields_of_mention(connection, entry.mention_id))


def _write_restores(connection: Connection, decided: Sequence[tuple[BackupEntry, RestoreStatus]]) -> None:
    """Restore the prior fields of every entry that is still at its written values."""
    for entry, status in decided:
        if status is RestoreStatus.RESTORED:
            restore_prior(connection, entry)


def _report(apply: bool, run_id: UUID, statuses: Counter[RestoreStatus]) -> RollbackReport:
    """Return the counts of one reverse run from the status of each of its backup rows."""
    return RollbackReport(
        applied=apply,
        run_id=run_id,
        backup_rows=sum(statuses.values()),
        restored_rows=statuses[RestoreStatus.RESTORED],
        already_restored=statuses[RestoreStatus.ALREADY_RESTORED],
        skipped_changed=statuses[RestoreStatus.SKIPPED_CHANGED],
        unknown_rows=statuses[RestoreStatus.UNKNOWN],
    )


def main() -> None:
    """Run the reverse against the configured database and print its counts as JSON."""
    args = build_parser().parse_args()
    with SessionLocal() as session:
        report = run_rollback(session, run_id=args.run_id, apply=args.apply)
    print(json.dumps(asdict(report), default=str, sort_keys=True))


if __name__ == "__main__":
    main()
