"""Backfill the evidence and verdict blob of each resolution decision (S4)."""

from __future__ import annotations

import uuid

from app.models.resolution import ResolutionDecision
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_decision(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the decision blob and its pointer."""


SOURCE = ColumnSource(
    name="resolution_decision.evidence",
    id_column=ResolutionDecision.id,
    pending=ResolutionDecision.storage_key.is_(None),
    pointer=PointerColumns(ResolutionDecision.storage_key, ResolutionDecision.content_sha256),
    writer=_write_decision,
)
SOURCES = (SOURCE,)
