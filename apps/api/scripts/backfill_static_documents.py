"""Refuse to backfill the document descriptions and requirement notes into R2 (S7, dropped by S14)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from app.models.document import Document, DocumentRequirement

from scripts.backfill_common import ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the document descriptions and requirement notes into R2 (S7); refused after S14."

DESCRIPTION_SOURCE: Final = dropped_source(
    "document.description",
    Document.id,
    PointerColumns(Document.description_storage_key, Document.description_sha256),
)
NOTES_SOURCE: Final = dropped_source(
    "document_requirement.notes",
    DocumentRequirement.id,
    PointerColumns(DocumentRequirement.notes_storage_key, DocumentRequirement.notes_sha256),
)
SOURCES: Final[tuple[ColumnSource, ...]] = (DESCRIPTION_SOURCE, NOTES_SOURCE)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the run with the dropped-source reason on stderr, or walk the sources if none is dropped."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
