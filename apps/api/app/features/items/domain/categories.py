"""Life-situation categories of a registry item, from the PVOG paths of its services (D4a, step 1)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from app.shared.taxonomy.category_types import PvogLeafMapping
from app.shared.taxonomy.pvog_path import PvogCrosswalk, PvogPath, mapped_leaf_for_path

MAPPED_STATE: Final = "mapped"
"""The leaf state that yields categories; a leaf under review yields none, as the category backfill decides."""


def category_scores(paths: Iterable[PvogPath], crosswalk: PvogCrosswalk) -> dict[str, float]:
    """Return each category's highest confidence over the paths that name a mapped leaf."""
    scores: dict[str, float] = {}
    for path in paths:
        leaf = _mapped_leaf(path, crosswalk)
        if leaf is not None:
            _keep_highest(scores, leaf)
    return scores


def build_crosswalk(leaves: Iterable[PvogLeafMapping], source_parents: Mapping[str, tuple[str, ...]]) -> PvogCrosswalk:
    """Return the crosswalk of the contract's leaf mappings and the source parents of each category."""
    return PvogCrosswalk(leaves={leaf.leaf_code: leaf for leaf in leaves}, source_parents=source_parents)


def _mapped_leaf(path: PvogPath, crosswalk: PvogCrosswalk) -> PvogLeafMapping | None:
    """Return the leaf of ``path`` when it maps and its state is ``mapped``."""
    leaf = mapped_leaf_for_path(path, crosswalk)
    return leaf if leaf is not None and leaf.state == MAPPED_STATE else None


def _keep_highest(scores: dict[str, float], leaf: PvogLeafMapping) -> None:
    """Raise the score of each category of ``leaf`` to its confidence when that is higher."""
    for code in leaf.category_codes:
        scores[code] = max(scores.get(code, 0.0), leaf.confidence)
