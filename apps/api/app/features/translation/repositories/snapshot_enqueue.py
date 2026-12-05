"""Reads of the page state the snapshot enqueue decides from: candidates, confidences, stored and open locales, phases."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.discovery.page_reads import ProcedurePageReads
from app.features.translation.domain.page_state import PageState
from app.features.translation.repositories.snapshot import SnapshotRepository
from app.features.translation.repositories.source import SourceRepository, get_phases_for_pages


class PageStateRepository:
    """Load the page state of many procedure pages in a fixed number of queries."""

    def __init__(self, session: Session) -> None:
        """Bind the reads to ``session``."""
        self._session = session
        self._pages = ProcedurePageReads.for_session(session)
        self._index = SnapshotRepository(session)
        self._source = SourceRepository(session)

    def load(self, shas: Mapping[UUID, str]) -> list[PageState]:
        """Read each page in ``shas``, which maps a catalogue row to the artifact sha it is translated from."""
        pages = list(shas)
        candidates = self._pages.candidate_ids_by_page(pages)
        scores = self._source.confidences_for(sorted({c for ids in candidates.values() for c in ids}))
        stored, open_locales = self._index.stored_shas(pages), self._index.open_locales(pages)
        phases = get_phases_for_pages(self._session, pages)
        return [
            PageState(
                page,
                sha,
                stored.get(page, {}),
                open_locales.get(page, frozenset()),
                _scores_of(candidates.get(page, ()), scores),
                phases.get(page, 1),
            )
            for page, sha in shas.items()
        ]


def _scores_of(candidate_ids: Sequence[UUID], scores: Mapping[UUID, float]) -> tuple[float, ...]:
    return tuple(scores[candidate_id] for candidate_id in candidate_ids)
