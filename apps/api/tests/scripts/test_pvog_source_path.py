"""PVOG parent gate: a seven-digit stored parent maps its leaf by the contract's three-digit source-parent prefix."""

from __future__ import annotations

from app.shared.taxonomy.category_types import PvogLeafMapping
from app.shared.taxonomy.pvog_path import PvogCrosswalk, PvogPath, mapped_leaf_for_path

LEAF = PvogLeafMapping(
    leaf_code="1072001",
    category_codes=("identity-and-documents",),
    confidence=0.9,
    state="mapped",
    reason="Ausweisdokumente",
    accepted_on=None,
)
CROSSWALK = PvogCrosswalk(
    leaves={LEAF.leaf_code: LEAF},
    source_parents={
        "identity-and-documents": ("107",),
        "taxes-and-finance": ("106",),
    },
)


def test_seven_digit_parent_maps_by_its_contract_prefix() -> None:
    """Happy path: a parent whose first three digits are a source parent of the leaf's category maps the leaf."""
    path = PvogPath(parent_code="1070000", leaf_code=LEAF.leaf_code)

    assert mapped_leaf_for_path(path, CROSSWALK) == LEAF


def test_prefix_of_another_category_does_not_map_the_leaf() -> None:
    """Negative path: a parent whose prefix is a source parent of another category maps nothing."""
    own_prefix = PvogPath(parent_code="1070000", leaf_code=LEAF.leaf_code)
    assert mapped_leaf_for_path(own_prefix, CROSSWALK) == LEAF

    other_prefix = PvogPath(parent_code="1060000", leaf_code=LEAF.leaf_code)

    assert mapped_leaf_for_path(other_prefix, CROSSWALK) is None
