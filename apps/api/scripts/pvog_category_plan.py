"""Plan the PVOG category backfill: which mentions take a path-mapped leaf's codes and confidence."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.shared.taxonomy.category_types import PvogLeafMapping

from scripts.pvog_source_path import PvogCrosswalk, PvogPath, mapped_leaf_for_path


class RowStatus(StrEnum):
    """Why one mention plans an update, or why it plans none."""

    PLANNED = "planned"
    ALREADY_SET = "already_set"
    NO_PATH = "no_path"
    LEAF_MISMATCH = "leaf_mismatch"
    LEAF_NOT_MAPPED = "leaf_not_mapped"
    PARENT_NOT_SOURCE = "parent_not_source"


@dataclass(frozen=True, slots=True)
class MentionLeaf:
    """One PVOG mention as the backfill reads it: its stored leaf, its stored source path and its category fields."""

    mention_id: UUID
    pvog_leaf_code: str | None
    category_codes: tuple[str, ...] | None
    direct_category_confidence: float | None
    source_path: PvogPath | None = None


@dataclass(frozen=True, slots=True)
class MentionUpdate:
    """The category fields one mention takes from its mapped path, and the stored row they were planned against."""

    read: MentionLeaf
    category_codes: tuple[str, ...]
    direct_category_confidence: float

    @property
    def mention_id(self) -> UUID:
        """Return the id of the mention this update writes."""
        return self.read.mention_id


@dataclass(frozen=True, slots=True)
class BackfillPlan:
    """The updates one planning pass produces, and how many rows each status accounts for."""

    updates: tuple[MentionUpdate, ...]
    counts: Counter[RowStatus]


def plan_updates(rows: Sequence[MentionLeaf], crosswalk: PvogCrosswalk) -> BackfillPlan:
    """Return one update per row whose path maps to a mapped leaf, and count why every other row plans none."""
    outcomes = [_plan_row(row, crosswalk) for row in rows]
    return BackfillPlan(
        updates=tuple(update for update, _ in outcomes if update is not None),
        counts=Counter(status for _, status in outcomes),
    )


def _plan_row(row: MentionLeaf, crosswalk: PvogCrosswalk) -> tuple[MentionUpdate | None, RowStatus]:
    """Return the row's update, or ``None`` with the status that says why it plans none."""
    leaf, status = _mapped_leaf_of_row(row, crosswalk)
    if leaf is None:
        return None, status
    update = MentionUpdate(row, leaf.category_codes, leaf.confidence)
    if _already_set(row, update):
        return None, RowStatus.ALREADY_SET
    return update, RowStatus.PLANNED


def _mapped_leaf_of_row(row: MentionLeaf, crosswalk: PvogCrosswalk) -> tuple[PvogLeafMapping | None, RowStatus]:
    """Return the mapped leaf the row's path names, or ``None`` with the status that says why there is none."""
    path = row.source_path
    if path is None:
        return None, RowStatus.NO_PATH
    if row.pvog_leaf_code not in (None, path.leaf_code):
        return None, RowStatus.LEAF_MISMATCH
    return _mapped_leaf_of_path(path, crosswalk)


def _mapped_leaf_of_path(path: PvogPath, crosswalk: PvogCrosswalk) -> tuple[PvogLeafMapping | None, RowStatus]:
    """Return the path's mapped leaf with status ``PLANNED``, or ``None`` with the status that says why it is not mapped."""
    leaf = mapped_leaf_for_path(path, crosswalk)
    if leaf is None:
        return None, _unmapped_status(path, crosswalk)
    if leaf.state != "mapped":
        return None, RowStatus.LEAF_NOT_MAPPED
    return leaf, RowStatus.PLANNED


def _unmapped_status(path: PvogPath, crosswalk: PvogCrosswalk) -> RowStatus:
    """Return ``PARENT_NOT_SOURCE`` for a known leaf under a non-source parent, otherwise ``LEAF_NOT_MAPPED``."""
    return RowStatus.PARENT_NOT_SOURCE if path.leaf_code in crosswalk.leaves else RowStatus.LEAF_NOT_MAPPED


def _already_set(row: MentionLeaf, update: MentionUpdate) -> bool:
    """Return whether the row already stores the update's category codes and direct confidence."""
    return (
        row.category_codes == update.category_codes
        and row.direct_category_confidence == update.direct_category_confidence
    )
