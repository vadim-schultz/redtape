"""Backfill the search text blob of each candidate and locale whose row has no pointer (S5)."""

from __future__ import annotations

import uuid

from app.models.search import CandidateSearchText
from app.shared.static_content import StaticContentStore
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_candidate(session: Session, blobs: StaticContentStore, candidate_id: uuid.UUID) -> None:
    """Stub until the green change: writes the search text blob of each pending locale of the candidate."""


SOURCE = ColumnSource(
    name="candidate_search_text.text",
    id_column=CandidateSearchText.candidate_id,
    pending=CandidateSearchText.text_storage_key.is_(None),
    pointer=PointerColumns(CandidateSearchText.text_storage_key, CandidateSearchText.text_content_sha256),
    writer=_write_candidate,
)
SOURCES = (SOURCE,)
