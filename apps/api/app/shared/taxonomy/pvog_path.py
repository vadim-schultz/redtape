"""PVOG life-situation paths: the parent and leaf of one path, and the leaf mapping that a path names (D4a).

The crawl stores each path of a record, and the category contract maps a leaf to categories. A path maps when its
leaf is in the contract and its parent's source parent is one of the categories' source parents.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from app.shared.taxonomy.category_types import PvogLeafMapping

SOURCE_PARENT_DIGITS: Final = 3
"""The contract lists three-digit source parents; a stored PVOG parent has seven digits, so the gate compares its prefix."""


@dataclass(frozen=True, slots=True)
class PvogPath:
    """The parent and leaf codes of one complete PVOG source path."""

    parent_code: str
    leaf_code: str


@dataclass(frozen=True, slots=True)
class PvogCrosswalk:
    """The PVOG leaf mappings and each category's source parent codes, as the category contract holds them."""

    leaves: Mapping[str, PvogLeafMapping]
    source_parents: Mapping[str, tuple[str, ...]]


def mapped_leaf_for_path(path: PvogPath, crosswalk: PvogCrosswalk) -> PvogLeafMapping | None:
    """Return the leaf's mapping when the path's parent is a source parent of at least one of its categories."""
    leaf = crosswalk.leaves.get(path.leaf_code)
    if leaf is None or not _parent_is_source(path.parent_code, leaf.category_codes, crosswalk.source_parents):
        return None
    return leaf


def _parent_is_source(
    parent_code: str, category_codes: tuple[str, ...], source_parents: Mapping[str, tuple[str, ...]]
) -> bool:
    """Return whether the source parent of ``parent_code`` is a source parent of at least one of ``category_codes``."""
    source_parent = parent_code[:SOURCE_PARENT_DIGITS]
    return any(source_parent in source_parents[code] for code in category_codes)
