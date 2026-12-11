"""Read the PVOG source path a catalogue row stores, and map its leaf the way the harvest maps it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.shared.taxonomy.category_types import PvogLeafMapping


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
    raise NotImplementedError("path_from_payload: path rule not implemented yet")


def mapped_leaf_for_path(path: PvogPath, crosswalk: PvogCrosswalk) -> PvogLeafMapping | None:
    """Return the leaf's mapping when the path's parent is a source parent of at least one of its categories."""
    raise NotImplementedError("mapped_leaf_for_path: path rule not implemented yet")
