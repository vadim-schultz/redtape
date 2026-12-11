"""Add the summary task kind and the document summary origin and input hash.

Revision ID: 20261211_document_summary
Revises: 20261210_procedure_categories
Create Date: 2026-12-11

Both document columns are nullable and stay ``NULL`` until a summary is stored. Postgres cannot remove enum labels,
so the downgrade deletes the summary tasks and leaves the ``summary`` label inert, as the 20261024 migration does.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261211_document_summary"
down_revision: str | None = "20261210_procedure_categories"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the ``summary`` label of the resolution task kind and the two nullable document columns."""
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE resolution_task_kind ADD VALUE IF NOT EXISTS 'summary'")
    op.add_column("document", sa.Column("summary_origin", sa.String(length=50), nullable=True))
    op.add_column("document", sa.Column("summary_input_hash", sa.String(length=64), nullable=True))


def downgrade() -> None:
    """Delete the summary tasks and drop the two document columns."""
    op.execute("DELETE FROM resolution_task WHERE kind = 'summary'")
    op.drop_column("document", "summary_input_hash")
    op.drop_column("document", "summary_origin")
