"""ORM models of the item registry: service keys, service entries and their link decisions (D1).

A key with a NULL ``document_id`` records that the key has no item. An entry belongs to its links through
``text_sha256``, and a decision is keyed by the same hash, so a change to a service's entries deletes no decision (I10).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DocumentServiceKey(Base):
    """One service key (Leika key) and the item it names, or ``NULL`` when the key has no item."""

    __tablename__ = "document_service_key"

    leika_key: Mapped[str] = mapped_column(String(14), primary_key=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class ServiceRequirement(Base):
    """One entry of a catalogue service, at its list position, with its German text."""

    __tablename__ = "service_requirement"
    __table_args__ = (
        UniqueConstraint("catalogue_service_id", "position", name="uq_service_requirement_service_position"),
        CheckConstraint(
            "entry_kind IN ('requirement', 'form')",
            name="ck_service_requirement_entry_kind",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    catalogue_service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("catalogue_service.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    text_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)


class EntryDecision(Base):
    """The link decision of one distinct entry text, keyed by the SHA-256 of that text."""

    __tablename__ = "entry_decision"
    __table_args__ = (CheckConstraint("outcome IN ('decided', 'invalid')", name="ck_entry_decision_outcome"),)

    text_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    linker_version: Mapped[str] = mapped_column(String(50), nullable=False)
    candidates_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class EntryLink(Base):
    """One item that an entry text links to, with the models that found and confirmed it."""

    __tablename__ = "entry_link"

    text_sha256: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("entry_decision.text_sha256", ondelete="CASCADE"),
        primary_key=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    finder_model: Mapped[str] = mapped_column(String(100), nullable=False)
    confirmer_model: Mapped[str] = mapped_column(String(100), nullable=False)
