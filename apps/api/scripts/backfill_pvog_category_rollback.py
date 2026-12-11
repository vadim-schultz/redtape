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
from dataclasses import asdict, dataclass, replace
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


@dataclass(frozen=True, slots=True)
class RollbackPlan:
    """The status each backup row of one run gets, read under the mention locks of the session that made the plan."""

    run_id: UUID
    decided: tuple[tuple[BackupEntry, RestoreStatus], ...]


def build_parser() -> argparse.ArgumentParser:
    """Return the operator parser; ``--apply`` is the only flag that enables writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=UUID, required=True, help="the run id that the apply reported")
    parser.add_argument(
        "--apply", action="store_true", help="restore the prior values; without it the run writes nothing"
    )
    return parser


def plan_rollback(session: Session, *, run_id: UUID) -> RollbackPlan:
    """Classify each backup row of one run against its mention's current fields; raise when the run has no rows."""
    connection = session.connection()
    entries = load_run_entries(connection, run_id)
    if not entries:
        raise UnknownRunError(f"no backup rows for run {run_id}")
    return RollbackPlan(run_id=run_id, decided=tuple(_decide(connection, entry) for entry in entries))


def preview_rollback(plan: RollbackPlan) -> RollbackReport:
    """Return the counts of a plan that is not applied: the dry run, which writes nothing."""
    return _report(plan)


def apply_rollback(session: Session, plan: RollbackPlan) -> RollbackReport:
    """Restore the rows that still hold their written values, commit once, and return the counts of the run."""
    _write_restores(session.connection(), plan.decided)
    session.commit()
    return replace(_report(plan), applied=True)


def _decide(connection: Connection, entry: BackupEntry) -> tuple[BackupEntry, RestoreStatus]:
    """Return the entry with the status its mention's current fields give it, locking the mention while it reads them."""
    return entry, classify_restore(entry, locked_fields_of_mention(connection, entry.mention_id))


def _write_restores(connection: Connection, decided: Sequence[tuple[BackupEntry, RestoreStatus]]) -> None:
    """Restore the prior fields of every entry that is still at its written values."""
    for entry, status in decided:
        if status is RestoreStatus.RESTORED:
            restore_prior(connection, entry)


def _report(plan: RollbackPlan) -> RollbackReport:
    """Return the counts of one reverse run from the status of each of its backup rows; the caller sets ``applied``."""
    statuses = Counter(status for _, status in plan.decided)
    return RollbackReport(
        applied=False,
        run_id=plan.run_id,
        backup_rows=sum(statuses.values()),
        restored_rows=statuses[RestoreStatus.RESTORED],
        already_restored=statuses[RestoreStatus.ALREADY_RESTORED],
        skipped_changed=statuses[RestoreStatus.SKIPPED_CHANGED],
        unknown_rows=statuses[RestoreStatus.UNKNOWN],
    )


def main() -> None:
    """Plan the reverse against the configured database, apply it only when asked, and print the counts as JSON."""
    args = build_parser().parse_args()
    with SessionLocal() as session:
        plan = plan_rollback(session, run_id=args.run_id)
        report = apply_rollback(session, plan) if args.apply else preview_rollback(plan)
    print(json.dumps(asdict(report), default=str, sort_keys=True))


if __name__ == "__main__":
    main()
