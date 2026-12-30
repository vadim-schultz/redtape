"""Refuse to backfill the catalogue source record and source description into R2 (S2, dropped by S14)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from app.models.discovery import CatalogueService

from scripts.backfill_common import ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the catalogue source record and source description into R2 (S2); refused after S14."

RAW_SOURCE: Final = dropped_source(
    "catalogue_service.raw_payload",
    CatalogueService.id,
    PointerColumns(CatalogueService.raw_payload_storage_key, CatalogueService.raw_payload_sha256),
)
DESCRIPTION_SOURCE: Final = dropped_source(
    "catalogue_service.description",
    CatalogueService.id,
    PointerColumns(CatalogueService.description_storage_key, CatalogueService.description_sha256),
)
SOURCES: Final[tuple[ColumnSource, ...]] = (RAW_SOURCE, DESCRIPTION_SOURCE)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the run with the dropped-source reason on stderr, or walk the sources if none is dropped."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
