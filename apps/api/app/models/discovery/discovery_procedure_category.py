"""Canonical category codes that a procedure's page states, one row per procedure, page and code."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.discovery.mixins import CreatedAtMixin


class DiscoveryProcedureCategory(CreatedAtMixin, Base):
    """One category code a procedure's page carries, kept even when no document is grounded from that page."""

    __tablename__ = "discovery_procedure_category"

    catalogue_service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("catalogue_service.id", ondelete="CASCADE"), primary_key=True
    )
    artifact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("discovery_artifact.id", ondelete="CASCADE"), primary_key=True
    )
    category_code: Mapped[str] = mapped_column(String(64), primary_key=True)
    extractor_version: Mapped[str] = mapped_column(String(32), nullable=False)
