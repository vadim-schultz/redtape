"""Backfill the metadata claim payloads of existing rows into R2 (S3)."""

from __future__ import annotations

import uuid

from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind
from app.shared.static_content import StaticContentStore
from sqlalchemy import and_
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_claim(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the claim payload blob and its pointer."""


SOURCE = ColumnSource(
    name="discovery_claim.payload",
    id_column=DiscoveryClaim.id,
    pending=and_(DiscoveryClaim.kind == DiscoveryClaimKind.METADATA, DiscoveryClaim.payload_pointer.is_(None)),
    pointer=PointerColumns(
        DiscoveryClaim.payload_pointer["storage_key"].as_string(),
        DiscoveryClaim.payload_pointer["content_sha256"].as_string(),
    ),
    writer=_write_claim,
)
SOURCES = (SOURCE,)
