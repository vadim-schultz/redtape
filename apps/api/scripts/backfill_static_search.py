"""Backfill the search text blob of each candidate whose search text row has no pointer (S5).

The search rebuild in ``backfill_search`` writes a blob only when the text hash changes, so rows whose hash is
unchanged keep no pointer. This walk points those rows at a blob of their stored text, per locale.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.search.services.search import SEARCH_TEXT_KIND
from app.models.search import CandidateSearchText
from app.shared.static_content import StaticContentStore
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the search text blob of each candidate and locale that has no pointer (S5)."


def _write_candidate(session: Session, blobs: StaticContentStore, candidate_id: uuid.UUID) -> None:
    """Put the stored text of each locale of ``candidate_id`` that has no pointer, then point its row at it."""
    rows = session.scalars(
        select(CandidateSearchText)
        .where(
            CandidateSearchText.candidate_id == candidate_id,
            CandidateSearchText.text_storage_key.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    for row in rows:
        pointer = blobs.put_json(SEARCH_TEXT_KIND, f"{row.candidate_id}/{row.locale}", {"text": row.text})
        row.text_storage_key = pointer.storage_key
        row.text_content_sha256 = pointer.content_sha256
        row.text_size_bytes = pointer.size_bytes


SOURCE = ColumnSource(
    name="candidate_search_text.text",
    id_column=CandidateSearchText.candidate_id,
    pending=CandidateSearchText.text_storage_key.is_(None),
    pointer=PointerColumns(CandidateSearchText.text_storage_key, CandidateSearchText.text_content_sha256),
    writer=_write_candidate,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the search text blobs and print one line."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
