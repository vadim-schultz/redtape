"""Keep the prior and the written category fields of each PVOG backfill apply, in the apply's own transaction."""

from __future__ import annotations

from collections.abc import Sequence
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


class PriorValues(NamedTuple):
    """The stored category codes and direct confidence of one mention, read before an apply writes it."""

    category_codes: list[str] | None
    direct_category_confidence: float | None


def check_reconciled(run_id: UUID, backup_rows: int, written_rows: int) -> None:
    """Raise :class:`BackupMismatchError` when the run's backup rows and its updated rows differ."""
    if backup_rows != written_rows:
        raise BackupMismatchError(f"run {run_id}: {backup_rows} backup rows for {written_rows} updated rows")


def capture_prior_values(connection: Connection, run_id: UUID, updates: Sequence[MentionUpdate]) -> int:
    """Insert one backup row per update whose mention still stores the planned values; return the rows inserted."""
    return sum(_capture_one(connection, run_id, update) for update in updates)


def _capture_one(connection: Connection, run_id: UUID, update: MentionUpdate) -> int:
    """Insert the backup row of one update whose mention still matches its plan; return 0 or 1."""
    prior = _locked_prior(connection, update)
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


def _locked_prior(connection: Connection, update: MentionUpdate) -> PriorValues | None:
    """Lock the planned mention row and return its stored values, or ``None`` when it no longer matches the plan."""
    row = connection.execute(
        select(MENTION.c.category_codes, MENTION.c.direct_category_confidence)
        .where(still_planned(update.read))
        .with_for_update()
    ).first()
    return None if row is None else PriorValues(row.category_codes, row.direct_category_confidence)
