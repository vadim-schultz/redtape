"""Reads of the page state the snapshot enqueue decides from: candidates, confidences, stored and open locales, phases."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.translation.domain.page_state import PageState
from app.features.translation.repositories.snapshot import SnapshotRepository
from app.features.translation.repositories.source import SourceRepository, get_phases_for_pages


class PageCandidateReads(Protocol):
    """Read the candidates that mention each procedure page."""

    def candidate_ids_by_page(self, catalogue_ids: Sequence[UUID]) -> dict[UUID, tuple[UUID, ...]]:
        """Return the candidates that mention each page in ``catalogue_ids``; a page without any is absent."""


class PageStateRepository:
    """Load the page state of many procedure pages in a fixed number of queries."""

    def __init__(self, session: Session, pages: PageCandidateReads) -> None:
        """Bind the reads to ``session`` and read the candidates of each page through ``pages``."""
        self._session = session
        self._candidate_reads = pages
        self._index = SnapshotRepository(session)
        self._source = SourceRepository(session)

    def load(self, shas: Mapping[UUID, str]) -> list[PageState]:
        """Read each page in ``shas``, which maps a catalogue row to the artifact sha it is translated from."""
        pages = list(shas)
        candidates = self._candidate_reads.candidate_ids_by_page(pages)
        scores = self._source.confidences_for(_all_candidates(candidates))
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


def _all_candidates(candidates: Mapping[UUID, Sequence[UUID]]) -> list[UUID]:
    """Return the distinct candidates that mention any page in ``candidates``, in id order."""
    return sorted({candidate_id for ids in candidates.values() for candidate_id in ids})


def _scores_of(candidate_ids: Sequence[UUID], scores: Mapping[UUID, float]) -> tuple[float, ...]:
    return tuple(scores[candidate_id] for candidate_id in candidate_ids)
