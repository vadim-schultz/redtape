"""Builders and readers shared by the PVOG backfill apply, rollback and crosswalk tests."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final, NamedTuple
from uuid import UUID

import sqlalchemy as sa
from app.features.discovery.services.catalogue_upsert import PAYLOAD_KIND
from app.models.discovery import (
    CatalogueService,
    DiscoveryCandidateMention,
    DiscoveryCandidateStatus,
    DiscoveryDocumentCandidate,
    DiscoveryMentionRole,
    DiscoverySource,
)
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.shared.object_store import InMemoryObjectStore
from app.shared.static_content import StaticContentStore
from app.shared.taxonomy.category_types import PvogLeafMapping
from app.shared.taxonomy.pvog_path import PvogCrosswalk
from scripts.backfill_pvog_category_codes import BackfillReport, apply_backfill, plan_backfill, preview_backfill
from scripts.backfill_pvog_category_rollback import RollbackReport, apply_rollback, plan_rollback, preview_rollback
from sqlalchemy import select
from sqlalchemy.orm import Session

from excerpt_bundle_support import remember_text

BIRTH_PARENT = "101"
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
CROSSWALK = PvogCrosswalk(
    leaves={MAPPED_LEAF.leaf_code: MAPPED_LEAF, REVIEW_LEAF.leaf_code: REVIEW_LEAF},
    source_parents={"birth-and-parenthood": (BIRTH_PARENT,)},
)
WRITTEN_CODES = ["birth-and-parenthood"]
WRITTEN_CONFIDENCE = 0.95

BACKUP = sa.table(
    "pvog_category_backfill_backup",
    sa.column("run_id", sa.Uuid()),
    sa.column("mention_id", sa.Uuid()),
    sa.column("prior_category_codes", sa.ARRAY(sa.String(length=64))),
    sa.column("prior_direct_category_confidence", sa.Float()),
    sa.column("written_category_codes", sa.ARRAY(sa.String(length=64))),
    sa.column("written_direct_category_confidence", sa.Float()),
    schema="pvog_backfill",
)


class BackupRow(NamedTuple):
    """One backup row as the tests read it: the prior and the written category fields of one mention in one run."""

    run_id: UUID
    mention_id: UUID
    prior_category_codes: list[str] | None
    prior_direct_category_confidence: float | None
    written_category_codes: list[str] | None
    written_direct_category_confidence: float | None


RECORDS: Final = InMemoryObjectStore()
"""The store that holds the source records of the planted catalogue rows, read through their pointers (S14)."""


def _keep_source_record(catalogue: CatalogueService, leaf_code: str) -> None:
    """Put the source record that names the row's PVOG path as a blob, and point the row at it."""
    record = {"_pvog_source_path": {"root_code": "1", "parent_code": BIRTH_PARENT, "leaf_code": leaf_code}}
    pointer = StaticContentStore(RECORDS).put_json(PAYLOAD_KIND, str(catalogue.id), record)
    catalogue.raw_payload_storage_key = pointer.storage_key
    catalogue.raw_payload_sha256 = pointer.content_sha256
    catalogue.raw_payload_size_bytes = pointer.size_bytes


def planted_mention(session: Session, leaf_code: str = MAPPED_LEAF.leaf_code) -> DiscoveryCandidateMention:
    """Insert one PVOG mention that carries ``leaf_code`` and no category fields, under a catalogue row whose path maps it."""
    jurisdiction = Jurisdiction(
        kind=JurisdictionKind.COUNTRY,
        code=f"T{uuid.uuid4().hex[:8]}",
        name_i18n={"en": "Testland"},
    )
    session.add(jurisdiction)
    session.flush()
    catalogue = CatalogueService(
        source=DiscoverySource.PVOG,
        external_id=f"svc-{uuid.uuid4().hex[:8]}",
        jurisdiction_id=jurisdiction.id,
        title_i18n={"de": "Leistung"},
        pipeline_stage="T0",
    )
    session.add(catalogue)
    session.flush()
    _keep_source_record(catalogue, leaf_code)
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
        source_field="details[0]",
        extractor="pvog-payload",
        extractor_version="1",
        pvog_leaf_code=leaf_code,
    )
    session.add(row)
    session.flush()
    remember_text(row.id, "Bitte mitbringen")
    return row


def stored(session: Session, mention_id: UUID) -> tuple[list[str] | None, float | None]:
    """Return the stored category codes and direct confidence of one mention, read from the database."""
    row = session.execute(
        select(
            DiscoveryCandidateMention.category_codes,
            DiscoveryCandidateMention.direct_category_confidence,
        ).where(DiscoveryCandidateMention.id == mention_id)
    ).one()
    return row.category_codes, row.direct_category_confidence


def backup_rows(session: Session, mention_ids: Sequence[UUID]) -> list[BackupRow]:
    """Return every backup row, across all runs, that names one of ``mention_ids``."""
    stmt = select(BACKUP).where(BACKUP.c.mention_id.in_(mention_ids)).order_by(BACKUP.c.mention_id)
    return [BackupRow(*row) for row in session.execute(stmt)]


def apply_run(session: Session) -> BackfillReport:
    """Plan and apply the backfill over the stored PVOG mentions with the test crosswalk, as the apply command does."""
    return apply_backfill(session, plan_backfill(session, crosswalk=CROSSWALK, store=RECORDS))


def dry_run(session: Session) -> BackfillReport:
    """Plan the backfill over the stored PVOG mentions and report its counts without writing, as the default command does."""
    return preview_backfill(plan_backfill(session, crosswalk=CROSSWALK, store=RECORDS))


def apply_reverse(session: Session, run_id: UUID) -> RollbackReport:
    """Plan and apply the reverse of one apply run."""
    return apply_rollback(session, plan_rollback(session, run_id=run_id))


def dry_reverse(session: Session, run_id: UUID) -> RollbackReport:
    """Plan the reverse of one apply run and report its counts without writing."""
    return preview_rollback(plan_rollback(session, run_id=run_id))
