"""Add the backup table of the PVOG category backfill, which keeps each apply run's prior and written values.

Revision ID: 20261211_pvog_category_backup
Revises: 20261211_document_summary
Create Date: 2026-12-11

The table sits in its own schema. Alembic's autogenerate compares only the default schema, so the table is not read as
a table to drop. The downgrade refuses while the table holds rows, so it never erases the record of an apply run.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261211_pvog_category_backup"
down_revision: str | None = "20261211_document_summary"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BACKUP_SCHEMA = "pvog_backfill"
BACKUP_TABLE = "pvog_category_backfill_backup"


def upgrade() -> None:
    """Create the backup schema and the backup table, keyed by apply run and mention."""
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {BACKUP_SCHEMA}")
    op.create_table(
        BACKUP_TABLE,
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("mention_id", sa.Uuid(), nullable=False),
        sa.Column("prior_category_codes", sa.ARRAY(sa.String(length=64)), nullable=True),
        sa.Column("prior_direct_category_confidence", sa.Float(), nullable=True),
        sa.Column("written_category_codes", sa.ARRAY(sa.String(length=64)), nullable=True),
        sa.Column("written_direct_category_confidence", sa.Float(), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("run_id", "mention_id", name="pk_pvog_category_backfill_backup"),
        schema=BACKUP_SCHEMA,
    )


def downgrade() -> None:
    """Refuse while the backup table holds rows; once it is empty, drop the table and its schema."""
    _refuse_while_rows_exist()
    op.drop_table(BACKUP_TABLE, schema=BACKUP_SCHEMA)
    op.execute(f"DROP SCHEMA IF EXISTS {BACKUP_SCHEMA}")


def _refuse_while_rows_exist() -> None:
    """Raise in the database when a backup row exists, so a downgrade cannot erase the only record of an apply run."""
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {BACKUP_SCHEMA}.{BACKUP_TABLE}) THEN
                RAISE EXCEPTION 'pvog backfill backup holds rows; restore each run with the reverse command first';
            END IF;
        END
        $$
        """
    )
