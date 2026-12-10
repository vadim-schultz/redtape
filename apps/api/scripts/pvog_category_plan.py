"""Plan the PVOG category backfill: which mentions take a mapped leaf's codes and confidence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.shared.taxonomy.category_types import PvogLeafMapping


@dataclass(frozen=True, slots=True)
class MentionLeaf:
    """One PVOG mention as the backfill reads it: its id, its stored leaf and its current category fields."""

    mention_id: UUID
    pvog_leaf_code: str | None
    category_codes: tuple[str, ...] | None
    direct_category_confidence: float | None


@dataclass(frozen=True, slots=True)
class MentionUpdate:
    """The category fields one mention takes from its mapped leaf."""

    mention_id: UUID
    category_codes: tuple[str, ...]
    direct_category_confidence: float


@dataclass(frozen=True, slots=True)
class BackfillPlan:
    """The updates one planning pass produces."""

    updates: tuple[MentionUpdate, ...]


def plan_updates(rows: Sequence[MentionLeaf], leaves: Mapping[str, PvogLeafMapping]) -> BackfillPlan:
    """Return one update per row whose leaf is mapped; rows with no leaf or a review leaf plan nothing."""
    updates: list[MentionUpdate] = []
    for row in rows:
        if row.pvog_leaf_code is None:
            continue
        leaf = leaves.get(row.pvog_leaf_code)
        if leaf is None or leaf.state != "mapped":
            continue
        updates.append(MentionUpdate(row.mention_id, leaf.category_codes, leaf.confidence))
    return BackfillPlan(updates=tuple(updates))
