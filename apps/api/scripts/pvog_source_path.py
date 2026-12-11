"""Read the PVOG source path a catalogue row stores, and map its leaf the way the harvest maps it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.shared.taxonomy.category_types import PvogLeafMapping

# The contract lists three-digit source parents; a stored PVOG parent has seven digits, so the gate compares its prefix.
SOURCE_PARENT_DIGITS = 3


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


def path_from_payload(raw: object) -> PvogPath | None:
    """Return the complete path stored under ``_pvog_source_path``, or ``None`` when a code is missing or blank."""
    if not isinstance(raw, dict):
        return None
    root, parent, leaf = (_code(raw.get(key)) for key in ("root_code", "parent_code", "leaf_code"))
    if root is None or parent is None or leaf is None:
        return None
    return PvogPath(parent_code=parent, leaf_code=leaf)


def mapped_leaf_for_path(path: PvogPath, crosswalk: PvogCrosswalk) -> PvogLeafMapping | None:
    """Return the leaf's mapping when the path's parent is a source parent of at least one of its categories."""
    leaf = crosswalk.leaves.get(path.leaf_code)
    if leaf is None or not _parent_is_source(path.parent_code, leaf.category_codes, crosswalk.source_parents):
        return None
    return leaf


def _code(value: object) -> str | None:
    """Return ``value`` stripped when it is a non-blank string; any other value gives ``None``."""
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _parent_is_source(
    parent_code: str, category_codes: tuple[str, ...], source_parents: Mapping[str, tuple[str, ...]]
) -> bool:
    """Return whether the source parent of ``parent_code`` is a source parent of at least one of ``category_codes``."""
    source_parent = _source_parent_of(parent_code)
    return any(source_parent in source_parents[code] for code in category_codes)


def _source_parent_of(parent_code: str) -> str:
    """Return the contract source-parent code that a stored PVOG parent names: its first ``SOURCE_PARENT_DIGITS``."""
    return parent_code[:SOURCE_PARENT_DIGITS]
