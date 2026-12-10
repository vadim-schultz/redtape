"""PVOG crosswalk backfill: a mapped leaf sets a mention's category codes, and a review leaf never does."""

from __future__ import annotations

import uuid
from uuid import UUID

from app.models.discovery import (
    CatalogueService,
    DiscoveryCandidateMention,
    DiscoveryCandidateStatus,
    DiscoveryDocumentCandidate,
    DiscoveryMentionRole,
    DiscoverySource,
)
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.shared.taxonomy.category_types import PvogLeafMapping
from scripts.backfill_pvog_category_codes import build_parser, run_backfill
from scripts.pvog_category_plan import MentionLeaf, MentionUpdate, plan_updates
from scripts.pvog_category_store import load_mention_leaves, write_updates
from sqlalchemy import select
from sqlalchemy.orm import Session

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

    assert plan.updates == (MentionUpdate(MENTION_ID, "1010100", ("birth-and-parenthood",), 0.95),)


def test_review_state_leaf_is_not_applied() -> None:
    """Negative path: a mention with a review leaf plans no update, so its codes and confidence stay unchanged."""
    row = MentionLeaf(MENTION_ID, "2020200", None, None)

    plan = plan_updates([row], {REVIEW_LEAF.leaf_code: REVIEW_LEAF})

    assert plan.updates == ()


LEAVES: dict[str, PvogLeafMapping] = {MAPPED_LEAF.leaf_code: MAPPED_LEAF, REVIEW_LEAF.leaf_code: REVIEW_LEAF}


def _jurisdiction(session: Session) -> Jurisdiction:
    """Insert a country for one test's catalogue and candidate rows."""
    country = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        code=f"T{uuid.uuid4().hex[:8]}",
        name_i18n={"en": "Testland"},
    )
    session.add(country)
    session.flush()
    return country


def _mention(session: Session, leaf_code: str) -> DiscoveryCandidateMention:
    """Insert one PVOG mention that carries ``leaf_code`` and no category codes, and return it."""
    jurisdiction = _jurisdiction(session)
    catalogue = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=f"svc-{uuid.uuid4().hex[:8]}",
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        raw_payload={},
        pipeline_stage="T0",
    )
    candidate = DiscoveryDocumentCandidate(
        jurisdiction_id=jurisdiction.id,
        key=f"k-{uuid.uuid4().hex[:8]}",
        title_i18n={"de": "Antrag"},
        status=DiscoveryCandidateStatus.STAGED,
    )
    session.add_all([catalogue, candidate])
    session.flush()
    row = DiscoveryCandidateMention(
        candidate_id=candidate.id,
        catalogue_service_id=catalogue.id,
        role=DiscoveryMentionRole.REQUIRED,
        excerpt="Bitte mitbringen",
        source_field="details[0]",
        extractor="pvog-payload",
        extractor_version="1",
        pvog_leaf_code=leaf_code,
    )
    session.add(row)
    session.flush()
    return row


def _stored(session: Session, mention_id: UUID) -> tuple[list[str] | None, float | None]:
    """Return the stored category codes and direct confidence of one mention, read from the database."""
    row = session.execute(
        select(
            DiscoveryCandidateMention.category_codes,
            DiscoveryCandidateMention.direct_category_confidence,
        ).where(DiscoveryCandidateMention.id == mention_id)
    ).one()
    return row.category_codes, row.direct_category_confidence


def test_apply_mode_writes_the_mapped_codes(db_session: Session) -> None:
    """Happy path, partner: the apply flag writes the mapped codes and confidence and leaves the review leaf alone."""
    mapped = _mention(db_session, MAPPED_LEAF.leaf_code)
    review = _mention(db_session, REVIEW_LEAF.leaf_code)

    report = run_backfill(db_session, apply=True, leaves=LEAVES)

    assert report.written_rows == 1
    assert _stored(db_session, mapped.id) == (["birth-and-parenthood"], 0.95)
    assert _stored(db_session, review.id) == (None, None)


def test_dry_run_writes_nothing(db_session: Session) -> None:
    """Negative path: the default invocation plans the update, writes no row, and leaves the mention unchanged."""
    mapped = _mention(db_session, MAPPED_LEAF.leaf_code)

    assert build_parser().parse_args([]).apply is False
    report = run_backfill(db_session, apply=False, leaves=LEAVES)

    assert report.planned_updates == 1
    assert report.written_rows == 0
    assert _stored(db_session, mapped.id) == (None, None)


def test_rerun_is_idempotent(db_session: Session) -> None:
    """Negative path: a second apply run plans no update, writes no row, and keeps the stored values."""
    mapped = _mention(db_session, MAPPED_LEAF.leaf_code)
    run_backfill(db_session, apply=True, leaves=LEAVES)
    after_first = _stored(db_session, mapped.id)

    second = run_backfill(db_session, apply=True, leaves=LEAVES)

    assert second.planned_updates == 0
    assert second.written_rows == 0
    assert _stored(db_session, mapped.id) == after_first


def test_write_updates_a_mention_whose_leaf_is_unchanged(db_session: Session) -> None:
    """Happy path, guard: a planned update writes its codes while the mention stores the leaf it was planned from."""
    mapped = _mention(db_session, MAPPED_LEAF.leaf_code)
    plan = plan_updates(load_mention_leaves(db_session), LEAVES)

    written = write_updates(db_session, plan.updates)

    assert written == 1
    assert _stored(db_session, mapped.id) == (["birth-and-parenthood"], 0.95)


def test_write_skips_a_mention_whose_leaf_changed_after_planning(db_session: Session) -> None:
    """Negative path: a planned update writes nothing once a re-harvest stores another leaf on the mention."""
    mapped = _mention(db_session, MAPPED_LEAF.leaf_code)
    plan = plan_updates(load_mention_leaves(db_session), LEAVES)
    mapped.pvog_leaf_code = REVIEW_LEAF.leaf_code
    db_session.flush()

    written = write_updates(db_session, plan.updates)

    assert written == 0
    assert _stored(db_session, mapped.id) == (None, None)
