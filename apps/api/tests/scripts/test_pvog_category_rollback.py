"""PVOG backfill rollback: the reverse restores one apply run's prior values, skips what changed since, and keeps the backup."""

from __future__ import annotations

import uuid

import pytest
from app.models.discovery import DiscoveryCandidateMention
from pvog_backfill_support import (
    CROSSWALK,
    WRITTEN_CODES,
    WRITTEN_CONFIDENCE,
    backup_rows,
    planted_mention,
    stored,
)
from scripts.backfill_pvog_category_codes import run_backfill
from sqlalchemy import delete
from sqlalchemy.orm import Session

pytestmark = pytest.mark.usefixtures("backup_table")

# Loop 2: the reverse restores one run. The command module is imported inside each test, so a missing command
# fails the test, not the collection of this file.


def test_reverse_apply_restores_the_prior_values_of_one_run(db_session: Session) -> None:
    """Happy path: after an apply, the reverse with --apply restores both mentions to their prior values and reports two restored rows."""
    from scripts.backfill_pvog_category_rollback import run_rollback

    first = planted_mention(db_session)
    second = planted_mention(db_session)
    applied = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)

    report = run_rollback(db_session, run_id=applied.run_id, apply=True)

    assert report.restored_rows == 2
    assert stored(db_session, first.id) == (None, None)
    assert stored(db_session, second.id) == (None, None)
    assert len(backup_rows(db_session, [first.id, second.id])) == 2


def test_reverse_rejects_an_unknown_run_id_and_changes_no_row(db_session: Session) -> None:
    """Negative path: an unknown run id raises an error that names the run id, and the reverse changes no mention."""
    from scripts.backfill_pvog_category_rollback import UnknownRunError, run_rollback

    mapped = planted_mention(db_session)
    run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    unknown = uuid.uuid4()

    with pytest.raises(UnknownRunError, match=str(unknown)):
        run_rollback(db_session, run_id=unknown, apply=True)

    assert stored(db_session, mapped.id) == (WRITTEN_CODES, WRITTEN_CONFIDENCE)


def test_reverse_skips_a_mention_changed_after_the_apply(db_session: Session) -> None:
    """Negative path: a mention changed after the apply is skipped and counted as changed, keeps its current value, and the counts reconcile."""
    from scripts.backfill_pvog_category_rollback import run_rollback

    restored = planted_mention(db_session)
    changed = planted_mention(db_session)
    applied = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    changed.category_codes = ["family-and-relationships"]
    changed.direct_category_confidence = 0.4
    db_session.flush()

    report = run_rollback(db_session, run_id=applied.run_id, apply=True)

    assert report.restored_rows == 1
    assert report.skipped_changed == 1
    assert (
        report.backup_rows
        == report.restored_rows + report.already_restored + report.skipped_changed + report.unknown_rows
    )
    assert stored(db_session, changed.id) == (["family-and-relationships"], 0.4)
    assert stored(db_session, restored.id) == (None, None)


def test_reverse_counts_a_deleted_mention_as_unknown(db_session: Session) -> None:
    """Negative path, added at implementation: a backup row whose mention was deleted is counted as unknown, and the other row is restored."""
    from scripts.backfill_pvog_category_rollback import run_rollback

    kept = planted_mention(db_session)
    gone = planted_mention(db_session)
    applied = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    db_session.execute(delete(DiscoveryCandidateMention).where(DiscoveryCandidateMention.id == gone.id))

    report = run_rollback(db_session, run_id=applied.run_id, apply=True)

    assert report.restored_rows == 1
    assert report.unknown_rows == 1
    assert report.backup_rows == 2
    assert stored(db_session, kept.id) == (None, None)


# Loop 3, reverse side: the reverse dry run writes nothing, and a second reverse restores nothing.


def test_reverse_dry_run_writes_nothing(db_session: Session) -> None:
    """Negative path: the reverse without --apply counts the rows it would restore and changes no mention or backup row."""
    from scripts.backfill_pvog_category_rollback import run_rollback

    mapped = planted_mention(db_session)
    applied = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    before = backup_rows(db_session, [mapped.id])

    report = run_rollback(db_session, run_id=applied.run_id, apply=False)

    assert report.applied is False
    assert report.restored_rows == 1
    assert stored(db_session, mapped.id) == (WRITTEN_CODES, WRITTEN_CONFIDENCE)
    assert backup_rows(db_session, [mapped.id]) == before


def test_reverse_rerun_counts_rows_as_already_restored(db_session: Session) -> None:
    """Negative path, added at implementation: a second reverse with --apply restores nothing and counts the row as already restored."""
    from scripts.backfill_pvog_category_rollback import run_rollback

    mapped = planted_mention(db_session)
    applied = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    run_rollback(db_session, run_id=applied.run_id, apply=True)

    report = run_rollback(db_session, run_id=applied.run_id, apply=True)

    assert report.restored_rows == 0
    assert report.already_restored == 1
    assert stored(db_session, mapped.id) == (None, None)
