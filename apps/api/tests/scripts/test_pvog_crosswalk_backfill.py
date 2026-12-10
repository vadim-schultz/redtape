"""PVOG crosswalk backfill: a mapped leaf sets a mention's category codes, and a review leaf never does."""

from __future__ import annotations

from uuid import UUID

from app.shared.taxonomy.category_types import PvogLeafMapping
from scripts.pvog_category_plan import MentionLeaf, MentionUpdate, plan_updates

MENTION_ID = UUID("0a6f3c2e-1b7d-4c8a-9e15-2f4d6b8c0a11")
MAPPED_LEAF = PvogLeafMapping(
    leaf_code="1010100",
    category_codes=("birth-and-parenthood",),
    confidence=0.95,
    state="mapped",
    reason="Vor der Geburt",
    accepted_on=None,
)
REVIEW_LEAF = PvogLeafMapping(
    leaf_code="2020200",
    category_codes=("birth-and-parenthood",),
    confidence=0.5,
    state="review",
    reason="Zuordnung offen",
    accepted_on=None,
)


def test_backfill_maps_a_leaf_to_category_codes() -> None:
    """Happy path: a mention with a mapped leaf and no codes takes the leaf's codes and confidence."""
    row = MentionLeaf(MENTION_ID, "1010100", None, None)

    plan = plan_updates([row], {MAPPED_LEAF.leaf_code: MAPPED_LEAF})

    assert plan.updates == (MentionUpdate(MENTION_ID, ("birth-and-parenthood",), 0.95),)


def test_review_state_leaf_is_not_applied() -> None:
    """Negative path: a mention with a review leaf plans no update, so its codes and confidence stay unchanged."""
    row = MentionLeaf(MENTION_ID, "2020200", None, None)

    plan = plan_updates([row], {REVIEW_LEAF.leaf_code: REVIEW_LEAF})

    assert plan.updates == ()
