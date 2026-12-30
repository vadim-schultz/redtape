"""Refuse to backfill the search text blob of each candidate and locale (S5, dropped by S14).

The inline ``candidate_search_text.text`` column that this walk seeded from is dropped, so no blob can be written from it.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from app.models.search import CandidateSearchText

from scripts.backfill_common import ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the search text blob of each candidate and locale (S5); refused after S14."

SOURCE: Final = dropped_source(
    "candidate_search_text.text",
    CandidateSearchText.candidate_id,
    PointerColumns(CandidateSearchText.text_storage_key, CandidateSearchText.text_content_sha256),
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the run with the dropped-source reason on stderr, or walk the sources if none is dropped."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
