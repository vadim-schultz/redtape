"""ORM models for documents and their requirement edges."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.models.base import Base
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentOrigin, native_enum
from app.models.taxonomy import Category, DocumentExternalClassification
from app.shared.static_content.pointer import StaticContentPointer
from app.url_normalization import normalize_url


def _stored_pointer(storage_key: str | None, digest: str | None, size: int | None) -> StaticContentPointer | None:
    """Return the pointer that three pointer columns hold, or ``None`` when any of them is empty."""
    if storage_key is None or digest is None or size is None:
        return None
    return StaticContentPointer(storage_key=storage_key, content_sha256=digest, size_bytes=size)


def _resolution_check_constraints() -> tuple[CheckConstraint, ...]:
    """Return the checks that keep the resolution columns of ``document`` in range and free of self-merges."""
    return (
        CheckConstraint(
            "resolution_confidence BETWEEN 0 AND 1", name="ck_document_resolution_confidence_unit_interval"
        ),
        CheckConstraint("merged_into_id IS NULL OR merged_into_id <> id", name="ck_document_not_merged_into_self"),
        CheckConstraint("item_kind IS NULL OR item_kind IN ('document', 'task')", name="ck_document_item_kind"),
    )


class Document(Base):
    """Bureaucratic document type in a jurisdiction scope.

    ``normalized_url`` is derived from ``official_url`` by the ``@validates`` hook below, so every ORM write keeps
    it in step. It is a stored copy for duplicate detection, not a source of truth. Staleness: if ``normalize_url``
    changes, existing values go stale (as ``Suggestion.normalized_url`` already can); the remedy is a new backfill
    migration, not an automatic rebuild job. The column is not unique because legacy data may already hold two
    documents with the same normalised URL.
    """

    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "slug", name="uq_document_jurisdiction_slug"),
        Index("ix_document_jurisdiction_normalized_url", "jurisdiction_id", "normalized_url"),
        *_resolution_check_constraints(),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jurisdiction.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(200), nullable=False)
    title_i18n: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    official_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Wider than official_url: re-encoding in normalize_url can lengthen a 500-character URL.
    normalized_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_group.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document.id", ondelete="RESTRICT"), nullable=True
    )
    resolution_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0, server_default=text("1"))
    origin: Mapped[DocumentOrigin] = mapped_column(
        native_enum(DocumentOrigin, "document_origin"),
        nullable=False,
        default=DocumentOrigin.SUGGESTION,
        server_default=text("'suggestion'"),
    )
    representative_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("discovery_document_candidate.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Set for a registry item only: a document to get, or a task to do (D1). NULL for every other row.
    item_kind: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # The prompt version that wrote the stored German summary; NULL until a summary is stored.
    summary_origin: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # The hash of the excerpts the stored summary was written from; a changed packet queues a new summary.
    summary_input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # The model that wrote the stored German text of a registry item (D3a); NULL for every other row.
    summary_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Pointer to the description blob (S7).
    description_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    jurisdiction: Mapped[Jurisdiction] = relationship("Jurisdiction")
    outgoing_requirements: Mapped[list[DocumentRequirement]] = relationship(
        "DocumentRequirement",
        foreign_keys="DocumentRequirement.parent_document_id",
        back_populates="parent_document",
    )
    categories: Mapped[list[Category]] = relationship("Category", secondary="document_category")
    external_classifications: Mapped[list[DocumentExternalClassification]] = relationship(
        "DocumentExternalClassification",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    @validates("official_url")
    def _sync_normalized_url(self, _key: str, value: str | None) -> str | None:
        """Keep ``normalized_url`` equal to ``normalize_url(official_url)``; return the value unchanged."""
        self.normalized_url = None if value is None else normalize_url(value)
        return value

    @property
    def description_pointer(self) -> StaticContentPointer | None:
        """Return the pointer to the description blob, or ``None`` for a row written before S7."""
        return _stored_pointer(self.description_storage_key, self.description_sha256, self.description_size_bytes)

    def set_description_pointer(self, pointer: StaticContentPointer) -> None:
        """Point the description columns at the blob ``pointer`` names; the column text is not changed here."""
        self.description_storage_key = pointer.storage_key
        self.description_sha256 = pointer.content_sha256
        self.description_size_bytes = pointer.size_bytes


class DocumentRequirement(Base):
    """Directed dependency: parent document requires another document in a jurisdiction scope."""

    __tablename__ = "document_requirement"
    __table_args__ = (
        UniqueConstraint(
            "parent_document_id",
            "required_document_id",
            "jurisdiction_id",
            name="uq_requirement_parent_required_jurisdiction",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    required_document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jurisdiction.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(50), nullable=False, server_default=text("'canonical'"))
    # Pointer to the notes blob (S7).
    notes_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)

    parent_document: Mapped[Document] = relationship(
        "Document",
        foreign_keys=[parent_document_id],
        back_populates="outgoing_requirements",
    )
    required_document: Mapped[Document] = relationship(
        "Document",
        foreign_keys=[required_document_id],
    )
    jurisdiction: Mapped[Jurisdiction] = relationship("Jurisdiction")

    @property
    def notes_pointer(self) -> StaticContentPointer | None:
        """Return the pointer to the notes blob, or ``None`` when the edge holds no notes blob."""
        return _stored_pointer(self.notes_storage_key, self.notes_sha256, self.notes_size_bytes)

    def set_notes_pointer(self, pointer: StaticContentPointer) -> None:
        """Point the notes columns at the blob ``pointer`` names; the column text is not changed here."""
        self.notes_storage_key = pointer.storage_key
        self.notes_sha256 = pointer.content_sha256
        self.notes_size_bytes = pointer.size_bytes
