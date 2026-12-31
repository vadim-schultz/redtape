"""Drop the inline payload of each discovery claim.

Revision ID: 20261231_contract_claim_payload
Revises: 20261230_contract_translation
Create Date: 2026-12-31

Contract step of the static content offload (S17, D-41). Every claim payload lives in its blob now, behind
``payload_pointer``, so the inline column is dropped. The upgrade refuses while any claim has no pointer (D-52): a claim
written by the previous release after the verify would otherwise lose its payload for good. The lock keeps that writer
out between the check and the drop. The downgrade re-creates the column empty, with the definition the model had before
the drop, so a downgrade past this revision restores the schema and no payload.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "20261231_contract_claim_payload"
down_revision: str | None = "20261230_contract_translation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "discovery_claim"

LOCK_SQL = sa.text(f"LOCK TABLE {TABLE} IN ACCESS EXCLUSIVE MODE")
GUARD_SQL = sa.text(
    """
    DO $$
    DECLARE unpointed integer;
    BEGIN
      SELECT count(*) INTO unpointed FROM discovery_claim
       WHERE coalesce(jsonb_typeof(payload_pointer), 'null') = 'null';
      IF unpointed > 0 THEN
        RAISE EXCEPTION 'discovery_claim: % row(s) have no payload pointer; run the claim backfill and verify first (D-52)', unpointed;
      END IF;
    END $$
    """
)


def upgrade() -> None:
    """Drop payload from discovery_claim, once every row has a pointer."""
    op.execute(LOCK_SQL)
    op.execute(GUARD_SQL)
    op.drop_column(TABLE, "payload")


def downgrade() -> None:
    """Re-create payload on discovery_claim empty, with the model's definition before the drop."""
    op.add_column(
        TABLE,
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
