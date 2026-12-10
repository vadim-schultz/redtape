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
    """The category fields one mention takes from its mapped leaf, and the leaf they were planned from."""

    mention_id: UUID
    pvog_leaf_code: str
    category_codes: tuple[str, ...]
    direct_category_confidence: float


@dataclass(frozen=True, slots=True)
class BackfillPlan:
    """The updates one planning pass produces."""

    updates: tuple[MentionUpdate, ...]


def plan_updates(rows: Sequence[MentionLeaf], leaves: Mapping[str, PvogLeafMapping]) -> BackfillPlan:
    """Return one update per row whose leaf is mapped; rows with no leaf or a review leaf plan nothing."""
    updates = (_row_update(row, leaves) for row in rows)
    return BackfillPlan(updates=tuple(update for update in updates if update is not None))


def _row_update(row: MentionLeaf, leaves: Mapping[str, PvogLeafMapping]) -> MentionUpdate | None:
    """Return the row's update from its mapped leaf, or ``None`` when no leaf applies or the row already holds it."""
    leaf = _mapped_leaf(row.pvog_leaf_code, leaves)
    if leaf is None:
        return None
    update = MentionUpdate(row.mention_id, leaf.leaf_code, leaf.category_codes, leaf.confidence)
    if _already_set(row, update):
        return None
    return update


def _already_set(row: MentionLeaf, update: MentionUpdate) -> bool:
    """Return whether the row already stores the update's category codes and direct confidence."""
    return (
        row.category_codes == update.category_codes
        and row.direct_category_confidence == update.direct_category_confidence
    )


def _mapped_leaf(leaf_code: str | None, leaves: Mapping[str, PvogLeafMapping]) -> PvogLeafMapping | None:
    """Return the mapping of ``leaf_code`` when it is mapped; ``None`` for no leaf, an unknown leaf or a review leaf."""
    if leaf_code is None:
        return None
    leaf = leaves.get(leaf_code)
    if leaf is None or leaf.state != "mapped":
        return None
    return leaf
