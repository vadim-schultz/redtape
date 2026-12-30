"""Refuse to backfill the excerpt bundle of each candidate (S6, dropped by S14).

The inline mention and edge excerpt columns that this walk seeded from are dropped, so no bundle can be written from them.
A candidate without a bundle keeps its pointer NULL and is reported, never given an empty bundle.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from app.models.discovery import DiscoveryDocumentCandidate

from scripts.backfill_common import ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the excerpt bundle of each candidate that has mentions or edges (S6); refused after S14."

SOURCE: Final = dropped_source(
    "discovery_document_candidate.excerpt_bundle",
    DiscoveryDocumentCandidate.id,
    PointerColumns(
        DiscoveryDocumentCandidate.excerpt_bundle_storage_key, DiscoveryDocumentCandidate.excerpt_bundle_sha256
    ),
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the run with the dropped-source reason on stderr, or walk the sources if none is dropped."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
