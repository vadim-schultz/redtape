"""Refuse to backfill the evidence and verdict blob of each resolution decision (S4, dropped by S14)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from app.models.resolution import ResolutionDecision

from scripts.backfill_common import ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the evidence and verdict blob of each resolution decision (S4); refused after S14."

SOURCE: Final = dropped_source(
    "resolution_decision.evidence",
    ResolutionDecision.id,
    PointerColumns(ResolutionDecision.storage_key, ResolutionDecision.content_sha256),
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the run with the dropped-source reason on stderr, or walk the sources if none is dropped."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
