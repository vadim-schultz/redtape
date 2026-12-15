"""The ordered checks a posted translation passes before anything is written; the first refusal settles the item."""

from __future__ import annotations

import enum
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from app.features.translation.domain.text import InvalidTextError, clean, clean_evidence
from app.models.translation import TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationCompleteItem, TranslationOutcome

HUMAN_EXISTS: Final = "human_exists"
SOURCE_CHANGED: Final = "german source changed"
EVIDENCE_HASH_MISMATCH: Final = "source hash does not match the german text"
"""The refusal of an evidence item whose hash is not the hash of the German text its task stores."""


class Settlement(enum.Enum):
    """What becomes of the task when its item is refused."""

    FAIL = "fail"
    COMPLETE = "complete"
    REQUEUE = "requeue"


@dataclass(frozen=True, slots=True)
class Refusal:
    """Why an item is not stored, what the worker is told and what happens to the task."""

    outcome: TranslationOutcome
    reason: str
    settlement: Settlement


class StoredRow(Protocol):
    """An index row as the checks see it: only who made the stored translation matters."""

    @property
    def source(self) -> TranslationSource:
        """Return who made the stored translation."""


@dataclass(frozen=True, slots=True)
class Facts:
    """What the checks read: the claimed task, the posted item, the current source hash and the stored row."""

    task: TranslationTask
    item: TranslationCompleteItem
    current_hash: str | None
    existing: StoredRow | None


def _bounds(facts: Facts) -> Refusal | None:
    try:
        clean(facts.item)
    except InvalidTextError as err:
        return Refusal(TranslationOutcome.REJECTED, str(err), Settlement.FAIL)
    return None


def _stale(facts: Facts) -> Refusal | None:
    leased_for = facts.task.source_hash
    if facts.item.source_hash == leased_for == facts.current_hash:
        return None
    return Refusal(TranslationOutcome.STALE, SOURCE_CHANGED, Settlement.REQUEUE)


def _human(facts: Facts) -> Refusal | None:
    if facts.existing is None or facts.existing.source is not TranslationSource.HUMAN:
        return None
    return Refusal(TranslationOutcome.REJECTED, HUMAN_EXISTS, Settlement.COMPLETE)


Check = Callable[[Facts], Refusal | None]
CHECKS: Final[tuple[Check, ...]] = (_bounds, _stale, _human)
"""The card and document checks in the order they run: text bounds, then staleness, then the human-translation guard."""


def _evidence_bounds(facts: Facts) -> Refusal | None:
    try:
        clean_evidence(facts.item)
    except InvalidTextError as err:
        return Refusal(TranslationOutcome.REJECTED, str(err), Settlement.FAIL)
    return None


def _evidence_hash(facts: Facts) -> Refusal | None:
    if facts.item.source_hash == facts.current_hash:
        return None
    return Refusal(TranslationOutcome.REJECTED, EVIDENCE_HASH_MISMATCH, Settlement.FAIL)


EVIDENCE_CHECKS: Final[tuple[Check, ...]] = (_evidence_bounds, _evidence_hash)
"""The evidence checks in the order they run: text bounds, then the hash of the German text the task stores."""


def first_refusal(facts: Facts, checks: Sequence[Check] = CHECKS) -> Refusal | None:
    """Return the refusal of the first of ``checks`` that fails, or ``None`` when the item may be stored."""
    return next((refusal for check in checks if (refusal := check(facts))), None)
