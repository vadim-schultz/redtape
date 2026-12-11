"""PVOG backfill apply: each apply writes one backup row per changed mention in the apply's transaction, and a failed apply writes none."""

from __future__ import annotations

from uuid import UUID

import pytest
from pvog_backfill_support import (
    WRITTEN_CODES,
    WRITTEN_CONFIDENCE,
    apply_run,
    backup_rows,
    dry_run,
    planted_mention,
    stored,
)
from scripts.pvog_category_backup import BackupMismatchError
from scripts.pvog_category_rows import MentionUpdate
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from scripts import pvog_category_store as store

pytestmark = pytest.mark.usefixtures("backup_table")

# Loop 1: the backup is written by the apply, in the apply's transaction.


def test_apply_writes_one_backup_row_per_changed_mention(db_session: Session) -> None:
    """Happy path: an apply over two planned mentions writes two backup rows, each holding the prior and written values."""
    first = planted_mention(db_session)
    second = planted_mention(db_session)

    report = apply_run(db_session)

    assert report.written_rows == 2
    rows = backup_rows(db_session, [first.id, second.id])
    assert len(rows) == 2
    assert {row.mention_id for row in rows} == {first.id, second.id}
    assert {row.run_id for row in rows} == {report.run_id}
    for row in rows:
        assert (row.prior_category_codes, row.prior_direct_category_confidence) == (None, None)
        assert (row.written_category_codes, row.written_direct_category_confidence) == (
            WRITTEN_CODES,
            WRITTEN_CONFIDENCE,
        )
    assert stored(db_session, first.id) == (WRITTEN_CODES, WRITTEN_CONFIDENCE)
    assert stored(db_session, second.id) == (WRITTEN_CODES, WRITTEN_CONFIDENCE)


def test_failed_update_leaves_no_backup_row_and_no_changed_mention(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative path: when the second update of an apply fails, the run writes no backup row and changes no mention."""
    first = planted_mention(db_session)
    second = planted_mention(db_session)
    real_write_one = store._write_one
    attempts: list[UUID] = []

    def write_one_failing_second(connection: Connection, update: MentionUpdate) -> int:
        """Write the first update and raise on the second, as a database error would mid-apply."""
        attempts.append(update.mention_id)
        if len(attempts) == 2:
            raise RuntimeError("injected failure on the second update")
        return real_write_one(connection, update)

    monkeypatch.setattr(store, "_write_one", write_one_failing_second)

    with pytest.raises(RuntimeError, match="injected failure"):
        apply_run(db_session)

    assert backup_rows(db_session, [first.id, second.id]) == []
    assert stored(db_session, first.id) == (None, None)
    assert stored(db_session, second.id) == (None, None)


def test_count_mismatch_rolls_back_the_whole_apply(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path, added at implementation: when the backup rows and the updated rows differ, the apply raises and rolls back every change."""
    first = planted_mention(db_session)
    second = planted_mention(db_session)
    monkeypatch.setattr(
        "scripts.backfill_pvog_category_codes.capture_prior_values",
        lambda connection, run_id, updates: 0,
    )

    with pytest.raises(BackupMismatchError):
        apply_run(db_session)

    assert backup_rows(db_session, [first.id, second.id]) == []
    assert stored(db_session, first.id) == (None, None)
    assert stored(db_session, second.id) == (None, None)


# Loop 3, apply side: the dry run and a rerun write no backup row.


def test_dry_run_writes_no_backup_row(db_session: Session) -> None:
    """Negative path: the default dry run plans the update, writes no backup row and names no run."""
    mapped = planted_mention(db_session)

    report = dry_run(db_session)

    assert report.planned_updates == 1
    assert backup_rows(db_session, [mapped.id]) == []
    assert report.run_id is None
    assert stored(db_session, mapped.id) == (None, None)


def test_rerun_plans_no_update_and_writes_no_backup_row(db_session: Session) -> None:
    """Negative path: a second apply plans no update and writes no backup row; the first run's row is kept."""
    mapped = planted_mention(db_session)
    first = apply_run(db_session)
    before = backup_rows(db_session, [mapped.id])

    second = apply_run(db_session)

    after = backup_rows(db_session, [mapped.id])
    assert second.planned_updates == 0
    assert second.written_rows == 0
    assert after == before
    assert all(row.run_id == first.run_id for row in after)
