"""PVOG crosswalk backfill: a stored source path maps a leaf only under a source parent, and a bare leaf never decides."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from app.shared.taxonomy.category_types import PvogLeafMapping
from app.shared.taxonomy.contract_loader import load_contract
from pvog_backfill_support import BIRTH_PARENT, CROSSWALK, MAPPED_LEAF, REVIEW_LEAF, planted_mention, stored
from scripts.backfill_pvog_category_codes import build_parser, load_crosswalk, run_backfill
from scripts.pvog_category_plan import MentionLeaf, RowStatus, plan_updates
from scripts.pvog_category_store import load_mention_leaves, write_updates
from scripts.pvog_source_path import PvogPath, mapped_leaf_for_path, path_from_payload
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from discovery_ingest.pvog.category_mapping import PvogCategoryEvidence

DISCOVERY_ROOT = Path(__file__).resolve().parents[3] / "discovery-ingest"
MENTION_ID = UUID("0a6f3c2e-1b7d-4c8a-9e15-2f4d6b8c0a11")
OTHER_PARENT = "102"
UNKNOWN_PARENT = "999"
MAPPED_PATH = PvogPath(parent_code=BIRTH_PARENT, leaf_code=MAPPED_LEAF.leaf_code)


# Loop 1: the path rule. The path's parent must be a source parent of the leaf's categories.


def test_path_under_a_source_parent_plans_the_leaf_codes() -> None:
    """Happy path: a row whose stored leaf matches its path, under a source parent, plans the leaf's codes and confidence."""
    row = MentionLeaf(MENTION_ID, MAPPED_LEAF.leaf_code, None, None, MAPPED_PATH)

    plan = plan_updates([row], CROSSWALK)

    assert [(u.mention_id, u.category_codes, u.direct_category_confidence) for u in plan.updates] == [
        (MENTION_ID, ("birth-and-parenthood",), 0.95)
    ]


def test_mapped_leaf_under_a_non_source_parent_plans_nothing() -> None:
    """Negative path: the leaf is mapped, but its path's parent is not a source parent of its categories; no update is planned."""
    other_parent = PvogPath(parent_code=OTHER_PARENT, leaf_code=MAPPED_LEAF.leaf_code)
    row = MentionLeaf(MENTION_ID, MAPPED_LEAF.leaf_code, None, None, other_parent)

    plan = plan_updates([row], CROSSWALK)

    assert plan.updates == ()
    assert plan.counts[RowStatus.PARENT_NOT_SOURCE] == 1


def test_review_state_leaf_is_not_applied() -> None:
    """Negative path: a review leaf under a source parent plans no update, so the mention keeps its codes."""
    review_path = PvogPath(parent_code=BIRTH_PARENT, leaf_code=REVIEW_LEAF.leaf_code)
    row = MentionLeaf(MENTION_ID, REVIEW_LEAF.leaf_code, None, None, review_path)

    plan = plan_updates([row], CROSSWALK)

    assert plan.updates == ()
    assert plan.counts[RowStatus.LEAF_NOT_MAPPED] == 1


def test_path_rule_agrees_with_the_discovery_oracle_for_every_leaf_and_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Happy and negative paths together: for every contract leaf and every parent code, the API rule matches evidence_for_path."""
    monkeypatch.syspath_prepend(str(DISCOVERY_ROOT))
    from discovery_ingest.pvog.category_mapping import LeafEntry, MachineCrosswalk
    from discovery_ingest.pvog.models import PvogSourcePath

    contract = load_contract()
    crosswalk = load_crosswalk()
    oracle = MachineCrosswalk(
        artifact_version=contract.artifact_version,
        pvog_source_version=contract.pvog_source_version,
        source_parents=crosswalk.source_parents,
        leaves={
            code: LeafEntry(leaf.category_codes, leaf.confidence, leaf.state, leaf.reason)
            for code, leaf in crosswalk.leaves.items()
        },
    )
    parents = sorted({parent for codes in crosswalk.source_parents.values() for parent in codes} | {UNKNOWN_PARENT})
    mapped_pairs = 0
    for leaf_code in crosswalk.leaves:
        for parent_code in parents:
            source = PvogSourcePath(root_code="1", parent_code=parent_code, leaf_code=leaf_code)
            expected = oracle.evidence_for_path(source)
            path = path_from_payload(source.as_raw())
            actual = None if path is None else mapped_leaf_for_path(path, crosswalk)
            assert _api_summary(actual) == _oracle_summary(expected), (leaf_code, parent_code)
            mapped_pairs += expected is not None
    assert 0 < mapped_pairs < len(crosswalk.leaves) * len(parents)


def _api_summary(leaf: PvogLeafMapping | None) -> tuple[tuple[str, ...], float, str] | None:
    """Return the fields the rule decides on, or ``None`` when no leaf maps."""
    return None if leaf is None else (leaf.category_codes, leaf.confidence, leaf.state)


def _oracle_summary(evidence: PvogCategoryEvidence | None) -> tuple[tuple[str, ...], float, str] | None:
    """Return the same fields from the discovery oracle's evidence, or ``None`` when no evidence maps."""
    return None if evidence is None else (evidence.category_codes, evidence.confidence, evidence.state)


# Loop 2: the missing path. A mention with no stored leaf still maps from its path; a bare stored leaf plans nothing.


def test_path_supplies_the_leaf_when_the_row_stores_none() -> None:
    """Happy path: a mention with no stored leaf but a stored path that maps plans the leaf's codes and confidence."""
    row = MentionLeaf(MENTION_ID, None, None, None, MAPPED_PATH)

    plan = plan_updates([row], CROSSWALK)

    assert [(u.mention_id, u.category_codes, u.direct_category_confidence) for u in plan.updates] == [
        (MENTION_ID, ("birth-and-parenthood",), 0.95)
    ]


def test_stored_leaf_without_a_path_plans_nothing() -> None:
    """Negative path: a mention with a stored leaf and no path plans nothing, so the bare leaf never decides a category."""
    row = MentionLeaf(MENTION_ID, MAPPED_LEAF.leaf_code, None, None, None)

    plan = plan_updates([row], CROSSWALK)

    assert plan.updates == ()
    assert plan.counts[RowStatus.NO_PATH] == 1


def test_path_that_disagrees_with_the_stored_leaf_plans_nothing() -> None:
    """Negative path, added at implementation: a stored leaf that differs from the path's leaf plans nothing, as the harvest refuses it."""
    row = MentionLeaf(MENTION_ID, REVIEW_LEAF.leaf_code, None, None, MAPPED_PATH)

    plan = plan_updates([row], CROSSWALK)

    assert plan.updates == ()
    assert plan.counts[RowStatus.LEAF_MISMATCH] == 1


# Loop 3: K2 behaviour, unchanged. Each mention below stores a source path, so the path rule is what plans it.


@pytest.mark.usefixtures("backup_table")
def test_apply_mode_writes_the_mapped_codes(db_session: Session) -> None:
    """Happy path, partner: the apply flag writes the path-mapped codes and confidence and leaves the review leaf alone."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)
    review = planted_mention(db_session, REVIEW_LEAF.leaf_code)

    report = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)

    assert report.written_rows == 1
    assert report.planned_updates == 1
    assert stored(db_session, mapped.id) == (["birth-and-parenthood"], 0.95)
    assert stored(db_session, review.id) == (None, None)


def test_dry_run_writes_nothing(db_session: Session) -> None:
    """Negative path: the default invocation plans the update, writes no row, and leaves the mention unchanged."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)

    assert build_parser().parse_args([]).apply is False
    report = run_backfill(db_session, apply=False, crosswalk=CROSSWALK)

    assert report.planned_updates == 1
    assert report.written_rows == 0
    assert stored(db_session, mapped.id) == (None, None)


@pytest.mark.usefixtures("backup_table")
def test_rerun_is_idempotent(db_session: Session) -> None:
    """Negative path: a second apply run plans no update, writes no row, and keeps the stored values."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)
    run_backfill(db_session, apply=True, crosswalk=CROSSWALK)
    after_first = stored(db_session, mapped.id)

    second = run_backfill(db_session, apply=True, crosswalk=CROSSWALK)

    assert second.planned_updates == 0
    assert second.written_rows == 0
    assert stored(db_session, mapped.id) == after_first


def test_write_updates_a_mention_whose_leaf_is_unchanged(db_session: Session) -> None:
    """Happy path, guard: a planned update writes its codes while the mention stores the leaf it was planned from."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)
    plan = plan_updates(load_mention_leaves(db_session), CROSSWALK)

    written = write_updates(db_session, plan.updates)

    assert written == 1
    assert stored(db_session, mapped.id) == (["birth-and-parenthood"], 0.95)


def test_write_skips_a_mention_whose_leaf_changed_after_planning(db_session: Session) -> None:
    """Negative path: a planned update writes nothing once a re-harvest stores another leaf on the mention."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)
    plan = plan_updates(load_mention_leaves(db_session), CROSSWALK)
    mapped.pvog_leaf_code = REVIEW_LEAF.leaf_code
    db_session.flush()

    written = write_updates(db_session, plan.updates)

    assert written == 0
    assert stored(db_session, mapped.id) == (None, None)


def test_write_skips_a_mention_whose_codes_changed_after_planning(db_session: Session) -> None:
    """Negative path, data-design DD12: a planned update writes nothing once a re-harvest stores other codes on the mention."""
    mapped = planted_mention(db_session, MAPPED_LEAF.leaf_code)
    plan = plan_updates(load_mention_leaves(db_session), CROSSWALK)
    mapped.category_codes = ["family-and-relationships"]
    db_session.flush()

    written = write_updates(db_session, plan.updates)

    assert written == 0
    assert stored(db_session, mapped.id) == (["family-and-relationships"], None)
