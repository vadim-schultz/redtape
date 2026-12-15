"""Subject a translation task to a candidate or a document, and add the index of document translations.

Revision ID: 20261212_document_translation
Revises: 20261211_pvog_category_backup
Create Date: 2026-12-12

Existing task rows take ``subject_kind = 'candidate'`` from the column default, so they keep their candidate and their
open index ``uq_translation_task_open``, which this migration does not touch. A document task names its document and
has no candidate; the check constraint allows exactly one subject. The document index mirrors the hash and provenance
of ``candidate_translation``. The text itself lives in ``description_i18n``, so the table has no storage key.

The downgrade deletes the document tasks first, because a task without a candidate cannot be restored.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261212_document_translation"
down_revision: str | None = "20261211_pvog_category_backup"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

translation_source = postgresql.ENUM("mt", "human", name="translation_source", create_type=False)

SUBJECT_CHECK = (
    "(subject_kind = 'candidate' AND candidate_id IS NOT NULL AND document_id IS NULL) "
    "OR (subject_kind = 'document' AND document_id IS NOT NULL AND candidate_id IS NULL)"
)
DOCUMENT_OPEN_PREDICATE = "status in ('pending', 'claimed') and document_id is not null"


def upgrade() -> None:
    """Add the subject columns to the task table, then create the document translation index."""
    _add_task_subject()
    _create_document_translation()


def downgrade() -> None:
    """Delete the document tasks, then drop the subject columns and the document translation index."""
    op.drop_table("document_translation")
    op.execute("DELETE FROM translation_task WHERE subject_kind = 'document'")
    op.drop_index("uq_translation_task_open_document", table_name="translation_task")
    op.drop_constraint("ck_translation_task_subject", "translation_task", type_="check")
    op.alter_column("translation_task", "candidate_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_column("translation_task", "document_id")
    op.drop_column("translation_task", "subject_kind")


def _add_task_subject() -> None:
    """Add ``subject_kind`` and ``document_id``, allow a task without a candidate, and index open document tasks."""
    op.add_column(
        "translation_task",
        sa.Column("subject_kind", sa.String(length=20), nullable=False, server_default=sa.text("'candidate'")),
    )
    op.add_column(
        "translation_task",
        sa.Column(
            "document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document.id", ondelete="CASCADE"), nullable=True
        ),
    )
    op.alter_column("translation_task", "candidate_id", existing_type=sa.Uuid(), nullable=True)
    op.create_check_constraint("ck_translation_task_subject", "translation_task", SUBJECT_CHECK)
    op.create_index(
        "uq_translation_task_open_document",
        "translation_task",
        ["document_id", "locale"],
        unique=True,
        postgresql_where=sa.text(DOCUMENT_OPEN_PREDICATE),
    )


def _create_document_translation() -> None:
    """Create ``document_translation``, keyed by document and locale."""
    op.create_table(
        "document_translation",
        sa.Column(
            "document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("locale", sa.String(16), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("source", translation_source, nullable=False, server_default=sa.text("'mt'")),
        sa.Column("engine", sa.String(50), nullable=False),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("document_id", "locale"),
    )
