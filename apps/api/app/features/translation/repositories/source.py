"""Reads of the German source of a translation: the unit of each candidate and the confidence that ranks it."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final, NamedTuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.candidates.repositories.descriptions import DescriptionRepository, MentionRef
from app.features.candidates.repositories.tag_scores import TagScoreRepository
from app.features.discovery.domain.excerpt_bundle import NO_MENTION, BundledMention
from app.features.discovery.repositories.base import SessionRepository
from app.features.translation.domain.unit import german_title
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.models.fair_selection_state import FairSelectionState
from app.shared.static_content import StaticContentPointer

CANDIDATE_PIPELINE: Final = "translation"
"""The fair_selection_state pipeline of candidates, the entities of the translation queue."""
PAGE_PIPELINE: Final = "snapshot_translation"
"""The fair_selection_state pipeline of procedure pages, the entities of the snapshot translation queue."""


class UnitSource(NamedTuple):
    """The German title of a candidate and the bundle slot of its best mention, which holds the description."""

    title: str
    mention: BundledMention


class SourceRepository(SessionRepository):
    """Read the German unit sources and the confidence of candidates."""

    def unit_sources(self, candidate_ids: Sequence[UUID]) -> dict[UUID, UnitSource]:
        """Return the unit source of every candidate that has a German title; the others are absent.

        The description is not read here: it is the excerpt that the bundle holds under the mention's key.
        """
        if not candidate_ids:
            return {}
        stmt = select(Candidate.id, Candidate.title_i18n).where(Candidate.id.in_(candidate_ids))
        titles = dict(self._session.execute(stmt).tuples().all())
        mentions = DescriptionRepository(self._session)
        best, pointers = mentions.best_mentions(candidate_ids), mentions.bundle_pointers(candidate_ids)
        return {
            candidate_id: UnitSource(title, _slot(best.get(candidate_id), pointers.get(candidate_id)))
            for candidate_id, title_i18n in titles.items()
            if (title := german_title(title_i18n))
        }

    def confidences_for(self, candidate_ids: Sequence[UUID]) -> dict[UUID, float]:
        """Return the confidence of each candidate as its card shows it: its best category score, ``0.0`` without one."""
        scored = TagScoreRepository(self._session).tag_scores_for(candidate_ids)
        return {
            candidate_id: scored[candidate_id][0].score if candidate_id in scored else 0.0
            for candidate_id in candidate_ids
        }


def _slot(best: MentionRef | None, pointer: StaticContentPointer | None) -> BundledMention:
    """Return where the best mention's excerpt sits in the candidate's bundle; a candidate without a mention has none."""
    return NO_MENTION if best is None else BundledMention(pointer, best.key)


def _phase_of(session: Session, pipeline: str, entity_id: UUID) -> int:
    """Return the phase of ``entity_id`` in ``pipeline``; phase 1 when it has no state yet."""
    state = (
        session.query(FairSelectionState)
        .filter(
            FairSelectionState.pipeline == pipeline,
            FairSelectionState.entity_id == entity_id,
        )
        .first()
    )
    return state.phase if state else 1


def get_phase_for_candidate(session: Session, candidate_id: UUID) -> int:
    """Read phase for a candidate; default to phase 1 if not found."""
    return _phase_of(session, CANDIDATE_PIPELINE, candidate_id)


def _phases_of(session: Session, pipeline: str, entity_ids: Sequence[UUID]) -> dict[UUID, int]:
    """Return the phase of each entity in ``entity_ids`` in ``pipeline`` in one query; phase 1 when it has no state."""
    if not entity_ids:
        return {}

    states = (
        session.query(FairSelectionState)
        .filter(
            FairSelectionState.pipeline == pipeline,
            FairSelectionState.entity_id.in_(entity_ids),
        )
        .all()
    )

    result = {s.entity_id: s.phase for s in states}

    # Fill in defaults for missing entries
    for entity_id in entity_ids:
        if entity_id not in result:
            result[entity_id] = 1

    return result


def get_phases_for_candidates(session: Session, candidate_ids: Sequence[UUID]) -> dict[UUID, int]:
    """Read phases for multiple candidates; fill in defaults for missing entries."""
    return _phases_of(session, CANDIDATE_PIPELINE, candidate_ids)


def get_phase_for_page(session: Session, catalogue_service_id: UUID) -> int:
    """Read phase for a page; default to phase 1 if not found."""
    return _phase_of(session, PAGE_PIPELINE, catalogue_service_id)


def get_phases_for_pages(session: Session, page_ids: Iterable[UUID]) -> dict[UUID, int]:
    """Read phases for multiple pages in one batch query; fill in defaults for missing entries."""
    return _phases_of(session, PAGE_PIPELINE, list(page_ids))
