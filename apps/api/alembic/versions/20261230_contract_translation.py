"""Drop the inline description of each translated card.

Revision ID: 20261230_contract_translation
Revises: 20261230_contract_requirement
Create Date: 2026-12-30

Contract step of the static content offload (S16). The upgrade drops the moved column; the title, the pointer columns
and the ids stay. The bytes stay in R2. The downgrade re-creates the column empty, with the definition the model had
before the drop, so a downgrade past R2 restores the schema and no text: the description is read from the object again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261230_contract_translation"
down_revision: str | None = "20261230_contract_requirement"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "candidate_translation"


def upgrade() -> None:
    """Drop description from candidate_translation."""
    op.drop_column(TABLE, "description")


def downgrade() -> None:
    """Re-create description on candidate_translation empty, with the model's definition before the drop."""
    op.add_column(TABLE, sa.Column("description", sa.Text(), nullable=True))
