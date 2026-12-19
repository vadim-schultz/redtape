"""Backfill the metadata claim payloads of existing rows into R2 (S3)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.discovery.services.claim_drafts import CLAIM_METADATA_KIND
from app.models.discovery import DiscoveryClaim, DiscoveryClaimKind
from app.schema.discovery.claim_payloads import pointer_column
from app.shared.static_content import StaticContentStore
from pydantic import JsonValue, TypeAdapter
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the metadata claim payloads of existing rows into R2 (S3)."
_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)


def _write_claim(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the payload of metadata claim ``row_id`` as a blob, then keep only its pointer in the row."""
    claim = session.get(DiscoveryClaim, row_id, with_for_update=True, populate_existing=True)
    if claim is None or claim.payload_pointer is not None:
        return
    payload = _JSON_VALUE.validate_python(claim.payload)
    pointer = blobs.put_json(CLAIM_METADATA_KIND, str(claim.discovery_entity_id), payload)
    claim.payload_pointer = pointer_column(pointer)


SOURCE = ColumnSource(
    name="discovery_claim.payload",
    id_column=DiscoveryClaim.id,
    pending=and_(
        DiscoveryClaim.kind == DiscoveryClaimKind.METADATA,
        func.coalesce(func.jsonb_typeof(DiscoveryClaim.payload_pointer), "null") == "null",
    ),
    pointer=PointerColumns(
        DiscoveryClaim.payload_pointer["storage_key"].as_string(),
        DiscoveryClaim.payload_pointer["content_sha256"].as_string(),
    ),
    writer=_write_claim,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the metadata claim payloads and print one line."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
