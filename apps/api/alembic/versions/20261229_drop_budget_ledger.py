"""Drop discovery_budget_ledger: the budget ledger goes with its routes and meter.

Revision ID: 20261229_drop_budget_ledger
Revises: 20261218_static_excerpt_bundle
Create Date: 2026-12-29

The downgrade recreates the empty table with the definition of ``20261028_budget_ledger``; the usage rows
are not restored.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261229_drop_budget_ledger"
down_revision: str | None = "20261218_static_excerpt_bundle"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("discovery_budget_ledger")


def downgrade() -> None:
    op.create_table(
        "discovery_budget_ledger",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("period", sa.String(length=10), nullable=False),
        sa.Column("resource", sa.String(length=40), nullable=False),
        sa.Column("used", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("exhausted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("period", "resource", name="uq_discovery_budget_ledger_period_resource"),
    )
