"""Backfill the mapped PVOG leaves of the category contract onto PVOG mentions, through each mention's source path.

A dry run is the default: it plans the updates and writes nothing. ``--apply`` writes the planned category codes and
direct confidence, and one backup row per changed mention under a new run id, in one transaction. A second apply run
plans no update. The output carries counts only.
"""

from __future__ import annotations

import argparse
import json
import uuid
from dataclasses import asdict, dataclass
from uuid import UUID

from app.db import SessionLocal
from app.shared.taxonomy.contract_loader import load_contract
from sqlalchemy.orm import Session

from scripts.pvog_category_backup import BackupMismatchError, capture_prior_values
from scripts.pvog_category_plan import BackfillPlan, RowStatus, plan_updates
from scripts.pvog_category_store import load_mention_leaves, write_updates
from scripts.pvog_source_path import PvogCrosswalk


@dataclass(frozen=True, slots=True)
class BackfillReport:
    """Counts of one backfill run; it names no mention and carries no mention text."""

    applied: bool
    run_id: UUID | None
    mentions_seen: int
    mentions_with_path: int
    mapped_by_path: int
    already_set: int
    planned_updates: int
    written_rows: int
    backup_rows: int
    skipped_no_path: int
    skipped_leaf_mismatch: int
    skipped_leaf_not_mapped: int
    skipped_parent_not_source: int


@dataclass(frozen=True, slots=True)
class WriteOutcome:
    """What one apply wrote: its run id, the backup rows it captured and the rows it updated."""

    run_id: UUID | None
    backup_rows: int
    written_rows: int


NO_WRITE = WriteOutcome(run_id=None, backup_rows=0, written_rows=0)


def build_parser() -> argparse.ArgumentParser:
    """Return the operator parser; ``--apply`` is the only flag that enables writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true", help="write the planned category codes; without it the run writes nothing"
    )
    return parser


def run_backfill(session: Session, *, apply: bool, crosswalk: PvogCrosswalk) -> BackfillReport:
    """Plan the backfill over the stored PVOG mentions, and write the planned rows only when ``apply`` is true."""
    plan = plan_updates(load_mention_leaves(session), crosswalk)
    outcome = _write_planned(session, plan) if apply else NO_WRITE
    return _report(apply, plan, outcome)


def _report(apply: bool, plan: BackfillPlan, outcome: WriteOutcome) -> BackfillReport:
    """Return the counts of one run from its plan: every planned row carries exactly one status."""
    counts = plan.counts
    seen = sum(counts.values())
    return BackfillReport(
        applied=apply,
        run_id=outcome.run_id,
        mentions_seen=seen,
        mentions_with_path=seen - counts[RowStatus.NO_PATH],
        mapped_by_path=counts[RowStatus.PLANNED] + counts[RowStatus.ALREADY_SET],
        already_set=counts[RowStatus.ALREADY_SET],
        planned_updates=len(plan.updates),
        written_rows=outcome.written_rows,
        backup_rows=outcome.backup_rows,
        skipped_no_path=counts[RowStatus.NO_PATH],
        skipped_leaf_mismatch=counts[RowStatus.LEAF_MISMATCH],
        skipped_leaf_not_mapped=counts[RowStatus.LEAF_NOT_MAPPED],
        skipped_parent_not_source=counts[RowStatus.PARENT_NOT_SOURCE],
    )


def _write_planned(session: Session, plan: BackfillPlan) -> WriteOutcome:
    """Capture the prior values and write the planned rows in one savepoint, then commit once.

    A failed update or a count mismatch rolls the savepoint back, so no backup row survives without its update.
    """
    run_id = uuid.uuid4()
    with session.begin_nested():
        backup_rows = capture_prior_values(session.connection(), run_id, plan.updates)
        written = write_updates(session, plan.updates)
        if backup_rows != written:
            raise BackupMismatchError(f"run {run_id}: {backup_rows} backup rows for {written} updated rows")
    session.commit()
    return WriteOutcome(run_id=run_id, backup_rows=backup_rows, written_rows=written)


def load_crosswalk() -> PvogCrosswalk:
    """Return the category contract's PVOG leaf mappings and each category's source parent codes."""
    contract = load_contract()
    return PvogCrosswalk(
        leaves={mapping.leaf_code: mapping for mapping in contract.pvog_leaf_mappings},
        source_parents={category.code: category.source_parent_codes for category in contract.categories},
    )


def main() -> None:
    """Run the backfill against the configured database and print its counts as JSON."""
    args = build_parser().parse_args()
    with SessionLocal() as session:
        report = run_backfill(session, apply=args.apply, crosswalk=load_crosswalk())
    print(json.dumps(asdict(report), default=str, sort_keys=True))


if __name__ == "__main__":
    main()
