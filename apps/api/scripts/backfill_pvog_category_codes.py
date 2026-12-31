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
from app.shared.object_store import ObjectStore
from app.shared.object_store.provider import get_object_store
from app.shared.taxonomy.contract_loader import load_contract
from app.shared.taxonomy.pvog_path import PvogCrosswalk
from sqlalchemy.orm import Session

from scripts.pvog_category_backup import capture_prior_values, check_reconciled
from scripts.pvog_category_plan import BackfillPlan, RowStatus, plan_updates
from scripts.pvog_category_store import load_mention_leaves, write_updates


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


def plan_backfill(session: Session, *, crosswalk: PvogCrosswalk, store: ObjectStore | None) -> BackfillPlan:
    """Plan the backfill over the stored PVOG mentions; it reads the mentions and their source records, and writes nothing."""
    return plan_updates(load_mention_leaves(session, store), crosswalk)


def preview_backfill(plan: BackfillPlan) -> BackfillReport:
    """Return the counts of a plan that is not applied: the dry run, which writes nothing."""
    return _report(plan, NO_WRITE)


def apply_backfill(session: Session, plan: BackfillPlan) -> BackfillReport:
    """Write the planned rows and their backup rows in one transaction, and return the counts of the run."""
    return _report(plan, _write_planned(session, plan))


def _report(plan: BackfillPlan, outcome: WriteOutcome) -> BackfillReport:
    """Return the counts of one run from its plan; an apply carries a run id, and a dry run carries none."""
    counts = plan.counts
    seen = sum(counts.values())
    return BackfillReport(
        applied=outcome.run_id is not None,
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
        check_reconciled(run_id, backup_rows, written)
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
    """Plan the backfill against the configured database, apply it only when asked, and print the counts as JSON."""
    args = build_parser().parse_args()
    with SessionLocal() as session:
        plan = plan_backfill(session, crosswalk=load_crosswalk(), store=get_object_store())
        report = apply_backfill(session, plan) if args.apply else preview_backfill(plan)
    print(json.dumps(asdict(report), default=str, sort_keys=True))


if __name__ == "__main__":
    main()
