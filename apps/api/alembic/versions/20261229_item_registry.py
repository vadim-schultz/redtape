"""Add the item registry: registry origin, item kind, PVOG paths, service keys, entries and link decisions.

Revision ID: 20261229_item_registry
Revises: 20261231_contract_claim_payload
Create Date: 2026-12-29

The registry origin is a new label of ``document_origin``, added in ``autocommit_block()`` as ``20261211_document_summary``
does. Postgres cannot remove enum labels, so the downgrade deletes the registry rows and leaves the label inert.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261229_item_registry"
down_revision: str | None = "20261231_contract_claim_payload"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ITEM_KIND_CHECK = "item_kind IS NULL OR item_kind IN ('document', 'task')"
ENTRY_KIND_CHECK = "entry_kind IN ('requirement', 'form')"
OUTCOME_CHECK = "outcome IN ('decided', 'invalid')"


def _add_document_columns() -> None:
    op.add_column("document", sa.Column("item_kind", sa.String(length=16), nullable=True))
    op.create_check_constraint("ck_document_item_kind", "document", ITEM_KIND_CHECK)
    op.add_column("catalogue_service", sa.Column("pvog_paths", postgresql.JSONB(), nullable=True))


def _create_key_table() -> None:
    op.create_table(
        "document_service_key",
        sa.Column("leika_key", sa.String(length=14), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("leika_key"),
    )
    op.create_index(op.f("ix_document_service_key_document_id"), "document_service_key", ["document_id"], unique=False)


def _create_entry_tables() -> None:
    op.create_table(
        "service_requirement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalogue_service_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("entry_kind", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_sha256", sa.String(length=64), nullable=False),
        sa.Column("condition", sa.Text(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.CheckConstraint(ENTRY_KIND_CHECK, name="ck_service_requirement_entry_kind"),
        sa.ForeignKeyConstraint(["catalogue_service_id"], ["catalogue_service.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("catalogue_service_id", "position", name="uq_service_requirement_service_position"),
    )
    op.create_index(
        op.f("ix_service_requirement_catalogue_service_id"),
        "service_requirement",
        ["catalogue_service_id"],
        unique=False,
    )
    op.create_index(op.f("ix_service_requirement_text_sha256"), "service_requirement", ["text_sha256"], unique=False)
    op.create_table(
        "entry_decision",
        sa.Column("text_sha256", sa.String(length=64), nullable=False),
        sa.Column("linker_version", sa.String(length=50), nullable=False),
        sa.Column("candidates_sha256", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(OUTCOME_CHECK, name="ck_entry_decision_outcome"),
        sa.PrimaryKeyConstraint("text_sha256"),
    )
    op.create_table(
        "entry_link",
        sa.Column("text_sha256", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("finder_model", sa.String(length=100), nullable=False),
        sa.Column("confirmer_model", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(["text_sha256"], ["entry_decision.text_sha256"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("text_sha256", "document_id"),
    )
    op.create_index(op.f("ix_entry_link_document_id"), "entry_link", ["document_id"], unique=False)


def upgrade() -> None:
    """Add the registry origin label, the item kind and PVOG paths, and the four item tables."""
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE document_origin ADD VALUE IF NOT EXISTS 'registry'")
    _add_document_columns()
    _create_key_table()
    _create_entry_tables()


def downgrade() -> None:
    """Drop the item tables, the registry rows and the new columns; the origin label stays inert."""
    op.drop_table("entry_link")
    op.drop_table("entry_decision")
    op.drop_table("service_requirement")
    op.drop_table("document_service_key")
    op.execute("DELETE FROM document WHERE origin = 'registry'")
    op.drop_column("catalogue_service", "pvog_paths")
    op.drop_constraint("ck_document_item_kind", "document", type_="check")
    op.drop_column("document", "item_kind")
