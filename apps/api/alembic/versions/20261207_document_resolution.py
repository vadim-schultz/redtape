"""Add document resolution: the resolution tables and the new document columns.

Revision ID: 20261207_document_resolution
Revises: 20261120_fair_selection_state
Create Date: 2026-12-07

Creates the group, run, decision, membership, alias and task tables. It adds to ``document`` the columns that
resolution reads: ``group_id``, ``merged_into_id``, ``resolution_confidence``, ``origin`` and
``representative_candidate_id``. Each new document column is nullable or has a default, so existing code keeps
working. The check constraints keep the confidence in [0, 1] and forbid a document from merging into itself.

The downgrade removes what this revision added. It leaves ``work_task_status`` in place, because the other task
queues still use it.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261207_document_resolution"
down_revision: str | None = "20261120_fair_selection_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

document_origin = postgresql.ENUM("suggestion", "resolved", name="document_origin", create_type=False)
resolution_outcome = postgresql.ENUM("joined", "created", name="resolution_outcome", create_type=False)
assignment_method = postgresql.ENUM(
    "alias", "score", "adjudicated", "singleton", name="assignment_method", create_type=False
)
resolution_run_status = postgresql.ENUM(
    "running", "completed", "failed", name="resolution_run_status", create_type=False
)
resolution_task_kind = postgresql.ENUM("candidate", "group", name="resolution_task_kind", create_type=False)
work_task_status = postgresql.ENUM(
    "pending", "claimed", "completed", "failed", name="work_task_status", create_type=False
)

_NEW_ENUM_TYPES = (document_origin, resolution_outcome, assignment_method, resolution_run_status, resolution_task_kind)
_UNIT_INTERVAL_CHECK = "ck_document_resolution_confidence_unit_interval"
_NOT_SELF_MERGE_CHECK = "ck_document_not_merged_into_self"
_GROUP_INDEX = "ix_document_group_id"
_OPEN_TASK_INDEX_WHERE = sa.text("status in ('pending', 'claimed')")


def upgrade() -> None:
    """Create the resolution enum types and tables, then extend ``document``."""
    for enum_type in _NEW_ENUM_TYPES:
        enum_type.create(op.get_bind(), checkfirst=True)
    _create_group_and_run()
    _extend_document()
    _create_decision_member_alias_and_task()


def downgrade() -> None:
    """Remove the tables, the document columns and the new enum types."""
    op.drop_table("resolution_task")
    op.drop_table("document_alias")
    op.drop_table("document_member")
    op.drop_table("resolution_decision")
    _shrink_document()
    op.drop_table("resolution_run")
    op.drop_table("document_group")
    for enum_type in reversed(_NEW_ENUM_TYPES):
        enum_type.drop(op.get_bind(), checkfirst=True)


def _create_group_and_run() -> None:
    """Create ``document_group`` and ``resolution_run``, which ``document`` and the decision rows refer to."""
    op.create_table(
        "document_group",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("label_i18n", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("code", name="uq_document_group_code"),
    )
    op.create_table(
        "resolution_run",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("algorithm_version", sa.String(50), nullable=False),
        sa.Column("calibration_version", sa.String(50), nullable=False),
        sa.Column("params", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("counts", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", resolution_run_status, nullable=False, server_default=sa.text("'running'")),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def _extend_document() -> None:
    """Add the resolution columns, their foreign keys, the two check constraints and the group index."""
    op.add_column(
        "document",
        sa.Column(
            "group_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document_group.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(_GROUP_INDEX, "document", ["group_id"])
    op.add_column(
        "document",
        sa.Column(
            "merged_into_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("document.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.add_column(
        "document",
        sa.Column("resolution_confidence", sa.Float(), nullable=False, server_default=sa.text("1")),
    )
    op.add_column(
        "document",
        sa.Column("origin", document_origin, nullable=False, server_default=sa.text("'suggestion'")),
    )
    op.add_column(
        "document",
        sa.Column(
            "representative_candidate_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("discovery_document_candidate.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_check_constraint(_UNIT_INTERVAL_CHECK, "document", "resolution_confidence BETWEEN 0 AND 1")
    op.create_check_constraint(_NOT_SELF_MERGE_CHECK, "document", "merged_into_id IS NULL OR merged_into_id <> id")


def _shrink_document() -> None:
    """Remove the resolution columns, their constraints and the group index from ``document``."""
    op.drop_constraint(_NOT_SELF_MERGE_CHECK, "document", type_="check")
    op.drop_constraint(_UNIT_INTERVAL_CHECK, "document", type_="check")
    op.drop_column("document", "representative_candidate_id")
    op.drop_column("document", "origin")
    op.drop_column("document", "resolution_confidence")
    op.drop_column("document", "merged_into_id")
    op.drop_index(_GROUP_INDEX, table_name="document")
    op.drop_column("document", "group_id")


def _create_decision_member_alias_and_task() -> None:
    """Create the decision, membership, alias and task tables with their indexes."""
    op.create_table(
        "resolution_decision",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("resolution_run.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "candidate_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("discovery_document_candidate.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("outcome", resolution_outcome, nullable=False),
        sa.Column("raw_score", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("adjudication", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("run_id", "candidate_id", name="uq_resolution_decision_run_candidate"),
    )
    op.create_table(
        "document_member",
        sa.Column(
            "candidate_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("discovery_document_candidate.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("method", assignment_method, nullable=False),
        sa.Column(
            "run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("resolution_run.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_document_member_document_id", "document_member", ["document_id"])
    _create_document_alias()
    _create_resolution_task()


def _create_document_alias() -> None:
    """Create ``document_alias`` and the index that serves the exact alias lookup by locale and normalized text."""
    op.create_table(
        "document_alias",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document.id", ondelete="CASCADE"), nullable=False),
        sa.Column("locale", sa.String(16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.UniqueConstraint(
            "document_id", "locale", "normalized_text", name="uq_document_alias_document_locale_normalized"
        ),
    )
    op.create_index("ix_document_alias_locale_normalized_text", "document_alias", ["locale", "normalized_text"])


def _create_resolution_task() -> None:
    """Create ``resolution_task`` with the lease columns of ``embedding_task``, plus ``kind``."""
    op.create_table(
        "resolution_task",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "candidate_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("discovery_document_candidate.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", resolution_task_kind, nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("locale", sa.String(16), nullable=False),
        sa.Column("text_hash", sa.String(64), nullable=False),
        sa.Column("status", work_task_status, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("100")),
        sa.Column("phase", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("not_before", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "claimed_by_api_key_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("api_key.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "uq_resolution_task_open",
        "resolution_task",
        ["candidate_id", "kind"],
        unique=True,
        postgresql_where=_OPEN_TASK_INDEX_WHERE,
    )
    op.create_index(
        "ix_resolution_task_status_priority_created_at",
        "resolution_task",
        ["status", "priority", "created_at"],
    )
