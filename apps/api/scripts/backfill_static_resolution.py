"""Backfill the evidence and verdict blob of each resolution decision (S4)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.resolution.services.decisions import DecisionBlob, put_decision_blob
from app.models.resolution import ResolutionDecision
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the evidence and verdict blob of each resolution decision (S4)."


def _write_decision(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the evidence and verdict of decision ``row_id`` as one blob, read it back, then point the row at it."""
    decision = session.get(ResolutionDecision, row_id, with_for_update=True, populate_existing=True)
    if decision is None or decision.storage_key is not None:
        return
    pointer = put_decision_blob(blobs, DecisionBlob(evidence=decision.evidence, adjudication=decision.adjudication))
    decision.storage_key = pointer.storage_key
    decision.content_sha256 = pointer.content_sha256
    decision.size_bytes = pointer.size_bytes


SOURCE = ColumnSource(
    name="resolution_decision.evidence",
    id_column=ResolutionDecision.id,
    pending=ResolutionDecision.storage_key.is_(None),
    pointer=PointerColumns(ResolutionDecision.storage_key, ResolutionDecision.content_sha256),
    writer=_write_decision,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the decision blobs and print one line."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
