"""ORM models for document resolution: memberships, aliases, groups, runs, decisions and the resolution task queue.

Candidates stay the building blocks. A resolution run assigns each candidate to exactly one document. Only
``document`` is a public entity; the rows here are derived from candidates and runs.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from pydantic import JsonValue
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid, func, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.discovery.enums import enum_values
from app.models.discovery.mixins import CreatedAtMixin, TimestampMixin
from app.models.search import WorkTaskStatus
from app.shared.static_content import StaticContentPointer


class DocumentOrigin(enum.StrEnum):
    """How a document row came to exist: an approved suggestion or the resolver."""

    SUGGESTION = "suggestion"
    RESOLVED = "resolved"


class ResolutionOutcome(enum.StrEnum):
    """What one resolution run did with one candidate."""

    JOINED = "joined"
    CREATED = "created"


class AssignmentMethod(enum.StrEnum):
    """How a candidate came to belong to its document."""

    ALIAS = "alias"
    SCORE = "score"
    ADJUDICATED = "adjudicated"
    SINGLETON = "singleton"


class ResolutionRunStatus(enum.StrEnum):
    """Lifecycle of one resolution run."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ResolutionTaskKind(enum.StrEnum):
    """Whether a resolution task works on one candidate, on one document group or on one document's summary."""

    CANDIDATE = "candidate"
    GROUP = "group"
    SUMMARY = "summary"


def native_enum(enum_cls: type[enum.StrEnum], name: str) -> SAEnum:
    """Return the native Postgres enum column type for ``enum_cls``, stored under the type ``name``."""
    return SAEnum(enum_cls, name=name, native_enum=True, values_callable=enum_values)


def _candidate_fk() -> ForeignKey:
    """Return a new foreign key to the candidate; rows disappear with their candidate."""
    return ForeignKey("discovery_document_candidate.id", ondelete="CASCADE")


class DocumentGroup(CreatedAtMixin, Base):
    """A set of sibling documents that belong together, linked by group and never merged."""

    __tablename__ = "document_group"
    __table_args__ = (UniqueConstraint("code", name="uq_document_group_code"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    label_i18n: Mapped[dict[str, JsonValue]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))


class ResolutionRun(CreatedAtMixin, Base):
    """One pass of the resolver; its versions name the rules that produced its decisions."""

    __tablename__ = "resolution_run"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    algorithm_version: Mapped[str] = mapped_column(String(50), nullable=False)
    calibration_version: Mapped[str] = mapped_column(String(50), nullable=False)
    params: Mapped[dict[str, JsonValue]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    counts: Mapped[dict[str, JsonValue]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    status: Mapped[ResolutionRunStatus] = mapped_column(
        native_enum(ResolutionRunStatus, "resolution_run_status"),
        nullable=False,
        default=ResolutionRunStatus.RUNNING,
        server_default=text("'running'"),
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ResolutionDecision(CreatedAtMixin, Base):
    """Append-only record of what one run decided for one candidate, with its evidence and any adjudication."""

    __tablename__ = "resolution_decision"
    __table_args__ = (UniqueConstraint("run_id", "candidate_id", name="uq_resolution_decision_run_candidate"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("resolution_run.id", ondelete="CASCADE"), nullable=False
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), _candidate_fk(), nullable=False)
    outcome: Mapped[ResolutionOutcome] = mapped_column(
        native_enum(ResolutionOutcome, "resolution_outcome"),
        nullable=False,
    )
    raw_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    evidence: Mapped[dict[str, JsonValue]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    adjudication: Mapped[dict[str, JsonValue] | None] = mapped_column(JSONB, nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    @property
    def evidence_pointer(self) -> StaticContentPointer | None:
        """Return the pointer to the decision blob, or ``None`` when no blob has been written for this decision."""
        if self.storage_key is None or self.content_sha256 is None or self.size_bytes is None:
            return None
        return StaticContentPointer(
            storage_key=self.storage_key, content_sha256=self.content_sha256, size_bytes=self.size_bytes
        )


class DocumentMember(Base):
    """The one document that a candidate belongs to; the primary key allows no second membership."""

    __tablename__ = "document_member"

    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        _candidate_fk(),
        primary_key=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    method: Mapped[AssignmentMethod] = mapped_column(
        native_enum(AssignmentMethod, "assignment_method"),
        nullable=False,
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("resolution_run.id", ondelete="RESTRICT"), nullable=False
    )
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class DocumentAlias(Base):
    """Another name of a document in one locale; aliases serve search and never enter candidate embeddings."""

    __tablename__ = "document_alias"
    __table_args__ = (
        UniqueConstraint(
            "document_id", "locale", "normalized_text", name="uq_document_alias_document_locale_normalized"
        ),
        Index("ix_document_alias_locale_normalized_text", "locale", "normalized_text"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document.id", ondelete="CASCADE"), nullable=False
    )
    locale: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)


class ResolutionTask(TimestampMixin, Base):
    """A leased unit of resolution work; it has the same lease columns as ``embedding_task``, plus ``kind``."""

    __tablename__ = "resolution_task"
    __table_args__ = (
        Index(
            "uq_resolution_task_open",
            "candidate_id",
            "kind",
            unique=True,
            postgresql_where=text("status in ('pending', 'claimed')"),
        ),
        Index("ix_resolution_task_status_priority_created_at", "status", "priority", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), _candidate_fk(), nullable=False)
    kind: Mapped[ResolutionTaskKind] = mapped_column(
        native_enum(ResolutionTaskKind, "resolution_task_kind"),
        nullable=False,
    )
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    locale: Mapped[str] = mapped_column(String(16), nullable=False)
    text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[WorkTaskStatus] = mapped_column(
        native_enum(WorkTaskStatus, "work_task_status"),
        nullable=False,
        default=WorkTaskStatus.PENDING,
        server_default=text("'pending'"),
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100, server_default=text("100"))
    phase: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    not_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claimed_by_api_key_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("api_key.id", ondelete="SET NULL"), nullable=True
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
