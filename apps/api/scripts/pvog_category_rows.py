"""The rows the PVOG category backfill plans over: what it reads, what it writes, and why a row plans nothing."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.shared.taxonomy.pvog_path import PvogPath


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
