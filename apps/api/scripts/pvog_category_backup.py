"""Keep the prior and the written category fields of each PVOG backfill apply, in the apply's own transaction."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import NamedTuple
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import Connection, select

from scripts.pvog_category_rows import MentionUpdate
from scripts.pvog_category_store import MENTION, still_planned

BACKUP_SCHEMA = "pvog_backfill"
BACKUP_TABLE = sa.Table(
    "pvog_category_backfill_backup",
    sa.MetaData(schema=BACKUP_SCHEMA),
    sa.Column("run_id", sa.Uuid(as_uuid=True), primary_key=True),
    sa.Column("mention_id", sa.Uuid(as_uuid=True), primary_key=True),
    sa.Column("prior_category_codes", sa.ARRAY(sa.String(length=64)), nullable=True),
    sa.Column("prior_direct_category_confidence", sa.Float(), nullable=True),
    sa.Column("written_category_codes", sa.ARRAY(sa.String(length=64)), nullable=True),
    sa.Column("written_direct_category_confidence", sa.Float(), nullable=True),
    sa.Column("captured_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
)


class BackupMismatchError(RuntimeError):
    """Raised when an apply captured a different number of backup rows than it updated, so the apply rolls back."""


class CategoryFields(NamedTuple):
    """The category codes and direct confidence of one mention, as stored, planned, backed up or written."""

    category_codes: list[str] | None
    direct_category_confidence: float | None


class BackupEntry(NamedTuple):
    """One backup row as the reverse reads it: its mention and the mention's fields before and after the apply."""

    mention_id: UUID
    prior: CategoryFields
    written: CategoryFields


class RestoreStatus(StrEnum):
    """What the reverse does with one backup row, or why it leaves the row's mention alone."""

    RESTORED = "restored"
    ALREADY_RESTORED = "already_restored"
    SKIPPED_CHANGED = "skipped_changed"
    UNKNOWN = "unknown"


def check_reconciled(run_id: UUID, backup_rows: int, written_rows: int) -> None:
    """Raise :class:`BackupMismatchError` when the run's backup rows and its updated rows differ."""
    if backup_rows != written_rows:
        raise BackupMismatchError(f"run {run_id}: {backup_rows} backup rows for {written_rows} updated rows")


def capture_prior_values(connection: Connection, run_id: UUID, updates: Sequence[MentionUpdate]) -> int:
    """Insert one backup row per update whose mention still stores the planned values; return the rows inserted."""
    return sum(_capture_one(connection, run_id, update) for update in updates)


def _capture_one(connection: Connection, run_id: UUID, update: MentionUpdate) -> int:
    """Insert the backup row of one update whose mention still matches its plan; return 0 or 1."""
    prior = _locked_fields(connection, still_planned(update.read))
    if prior is None:
        return 0
    connection.execute(
        BACKUP_TABLE.insert().values(
            run_id=run_id,
            mention_id=update.mention_id,
            prior_category_codes=prior.category_codes,
            prior_direct_category_confidence=prior.direct_category_confidence,
            written_category_codes=list(update.category_codes),
            written_direct_category_confidence=update.direct_category_confidence,
        )
    )
    return 1


def _locked_fields(connection: Connection, condition: sa.ColumnElement[bool]) -> CategoryFields | None:
    """Lock the first mention row that matches ``condition`` and return its fields, or ``None`` when none matches."""
    row = connection.execute(
        select(MENTION.c.category_codes, MENTION.c.direct_category_confidence).where(condition).with_for_update()
    ).first()
    return None if row is None else CategoryFields(row.category_codes, row.direct_category_confidence)


def load_run_entries(connection: Connection, run_id: UUID) -> list[BackupEntry]:
    """Return the backup rows of one run, in mention order; an unknown run returns an empty list."""
    stmt = select(BACKUP_TABLE).where(BACKUP_TABLE.c.run_id == run_id).order_by(BACKUP_TABLE.c.mention_id)
    return [
        BackupEntry(
            mention_id=row.mention_id,
            prior=CategoryFields(row.prior_category_codes, row.prior_direct_category_confidence),
            written=CategoryFields(row.written_category_codes, row.written_direct_category_confidence),
        )
        for row in connection.execute(stmt)
    ]


def locked_fields_of_mention(connection: Connection, mention_id: UUID) -> CategoryFields | None:
    """Lock one mention row and return its current fields, or ``None`` when the mention no longer exists."""
    return _locked_fields(connection, MENTION.c.id == mention_id)


def classify_restore(entry: BackupEntry, current: CategoryFields | None) -> RestoreStatus:
    """Return what the reverse does with one backup row, given its mention's current fields; it never overwrites a change."""
    if current is None:
        return RestoreStatus.UNKNOWN
    if current == entry.written:
        return RestoreStatus.RESTORED
    if current == entry.prior:
        return RestoreStatus.ALREADY_RESTORED
    return RestoreStatus.SKIPPED_CHANGED


def restore_prior(connection: Connection, entry: BackupEntry) -> None:
    """Write the prior fields of one backup row back to its mention."""
    connection.execute(
        MENTION.update()
        .where(MENTION.c.id == entry.mention_id)
        .values(
            category_codes=entry.prior.category_codes,
            direct_category_confidence=entry.prior.direct_category_confidence,
        )
    )
