"""The state of one procedure page as the snapshot enqueue reads it, and the rules that decide each locale's need."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.translation.domain.plan import Classification
from app.features.translation.domain.priority import snapshot_first_priority, snapshot_retranslation_priority


@dataclass(frozen=True, slots=True)
class PageState:
    """One procedure page as the enqueue reads it.

    ``stored`` maps a locale to the artifact sha its stored translation was made from; a skip marker counts as stored.
    ``open_locales`` are the locales with an open (pending or claimed) task. ``confidences`` holds the card confidence of
    each candidate that mentions the page. ``phase`` is the phase from fair_selection_state, defaulting to 1.
    """

    catalogue_service_id: UUID
    artifact_sha256: str
    stored: Mapping[str, str]
    open_locales: frozenset[str]
    confidences: tuple[float, ...]
    phase: int = 1

    @property
    def has_candidates(self) -> bool:
        """Return whether a candidate mentions the page."""
        return bool(self.confidences)

    @property
    def known_locales(self) -> frozenset[str]:
        """Return the locales the page is translated into or has queued."""
        return frozenset(self.stored) | self.open_locales


LocalesOf = Callable[[PageState], Sequence[str]]
"""The rule an entry point applies: the target locales of a page that it covers."""


def classify(page: PageState, locale: str) -> Classification:
    """Return what ``locale`` of ``page`` needs: nothing when its stored translation matches the artifact."""
    if locale not in page.stored:
        return Classification.MISSING
    return Classification.CURRENT if page.stored[locale] == page.artifact_sha256 else Classification.STALE


def is_skipped(kind: Classification) -> bool:
    """Return whether a slot of ``kind`` needs no task: its stored translation already matches the artifact."""
    return kind is Classification.CURRENT


def priority_of(page: PageState, locale: str) -> int:
    """Rank a first translation by the page's best candidate and phase, and a stale one behind every first translation."""
    if locale in page.stored:
        return snapshot_retranslation_priority(page.confidences, phase=page.phase)
    return snapshot_first_priority(page.confidences, phase=page.phase)
