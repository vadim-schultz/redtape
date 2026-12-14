"""Let a translation task name an evidence text by the SHA-256 of its German text, and index the open evidence tasks.

Revision ID: 20261214_evidence_task_subject
Revises: 20261214_evidence_translation
Create Date: 2026-12-14

Existing task rows keep ``subject_kind = 'candidate'`` and their candidate, so the candidate index ``uq_translation_task_open``
is untouched. An evidence task names neither a candidate nor a document: its key is the SHA-256 of the German text, and the
text itself is kept in ``evidence_text`` so that a claim can serve it. The check constraint allows exactly one subject of
the three kinds. The downgrade deletes the evidence tasks first, because a task without a subject cannot be restored.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_evidence_task_subject"
down_revision: str | None = "20261214_evidence_translation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SUBJECT_CHECK = (
    "(subject_kind = 'candidate' AND candidate_id IS NOT NULL AND document_id IS NULL AND evidence_sha256 IS NULL) "
    "OR (subject_kind = 'document' AND document_id IS NOT NULL AND candidate_id IS NULL AND evidence_sha256 IS NULL) "
    "OR (subject_kind = 'evidence' AND evidence_sha256 IS NOT NULL AND candidate_id IS NULL AND document_id IS NULL)"
)
PREVIOUS_SUBJECT_CHECK = (
    "(subject_kind = 'candidate' AND candidate_id IS NOT NULL AND document_id IS NULL) "
    "OR (subject_kind = 'document' AND document_id IS NOT NULL AND candidate_id IS NULL)"
)
EVIDENCE_OPEN_PREDICATE = "status in ('pending', 'claimed') and evidence_sha256 is not null"


def upgrade() -> None:
    """Add the evidence columns, widen the subject check, and index the open evidence tasks by hash and locale."""
    op.add_column("translation_task", sa.Column("evidence_sha256", sa.String(length=64), nullable=True))
    op.add_column("translation_task", sa.Column("evidence_text", sa.Text(), nullable=True))
    op.drop_constraint("ck_translation_task_subject", "translation_task", type_="check")
    op.create_check_constraint("ck_translation_task_subject", "translation_task", SUBJECT_CHECK)
    op.create_index(
        "uq_translation_task_open_evidence",
        "translation_task",
        ["evidence_sha256", "locale"],
        unique=True,
        postgresql_where=sa.text(EVIDENCE_OPEN_PREDICATE),
    )


def downgrade() -> None:
    """Delete the evidence tasks, then drop the evidence index, columns and subject; restore the two-subject check."""
    op.execute("DELETE FROM translation_task WHERE subject_kind = 'evidence'")
    op.drop_index("uq_translation_task_open_evidence", table_name="translation_task")
    op.drop_constraint("ck_translation_task_subject", "translation_task", type_="check")
    op.create_check_constraint("ck_translation_task_subject", "translation_task", PREVIOUS_SUBJECT_CHECK)
    op.drop_column("translation_task", "evidence_text")
    op.drop_column("translation_task", "evidence_sha256")
