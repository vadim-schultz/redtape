"""Backfill the inline payload of every existing claim into R2 (S3, S17, D-51).

The walk reads the inline ``payload`` column through a table declaration, because the model no longer maps it after the
S17 contract. Once the column is dropped the script refuses before it opens a walk, exits 3, and writes nothing (D-42).
"""

from __future__ import annotations

import sys
import uuid
from collections.abc import Sequence
from typing import Final

from app.db import SessionLocal
from app.features.discovery.services.claim_drafts import CLAIM_METADATA_KIND
from app.schema.discovery.claim_payloads import pointer_value
from app.shared.static_content import StaticContentStore
from pydantic import JsonValue, TypeAdapter
from sqlalchemy import String, Uuid, column, func, select, table, text, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from scripts.backfill_common import EXIT_REFUSED, ColumnSource, PointerColumns, dropped_source, run_cli

DESCRIPTION: Final = "Backfill the inline payload of every existing claim into R2 (S3, S17)."
SOURCE_NAME: Final = "discovery_claim.payload"
_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)

LEGACY_CLAIMS = table(
    "discovery_claim",
    column("id", Uuid),
    column("kind", String),
    column("discovery_entity_id", Uuid),
    column("payload", JSONB),
    column("payload_pointer", JSONB),
)
"""The claim table as the walk reads it: the inline column is not on the model after S17, so the walk names it here."""

INLINE_COLUMN_PRESENT_SQL: Final = text(
    "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
    "WHERE table_schema = current_schema() AND table_name = 'discovery_claim' AND column_name = 'payload')"
)


def inline_column_present(session: Session) -> bool:
    """Return whether ``discovery_claim`` still has its inline ``payload`` column."""
    return bool(session.scalar(INLINE_COLUMN_PRESENT_SQL))


def refusal_message() -> str:
    """Return the one-line reason a refused run prints to stderr."""
    return f"refused: {SOURCE_NAME}: the inline column is dropped by S17; the backfill refuses and writes nothing"


def _write_claim(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the inline payload of claim ``row_id`` as a blob, then set its pointer; a row that has a pointer is left alone."""
    row = session.execute(
        select(LEGACY_CLAIMS.c.discovery_entity_id, LEGACY_CLAIMS.c.payload, LEGACY_CLAIMS.c.payload_pointer)
        .where(LEGACY_CLAIMS.c.id == row_id)
        .with_for_update()
    ).one_or_none()
    if row is None or row.payload_pointer is not None:
        return
    pointer = blobs.put_json(
        CLAIM_METADATA_KIND, str(row.discovery_entity_id), _JSON_VALUE.validate_python(row.payload)
    )
    session.execute(
        update(LEGACY_CLAIMS).where(LEGACY_CLAIMS.c.id == row_id).values(payload_pointer=pointer_value(pointer))
    )


SOURCE: Final = ColumnSource(
    name=SOURCE_NAME,
    id_column=LEGACY_CLAIMS.c.id,
    pending=func.coalesce(func.jsonb_typeof(LEGACY_CLAIMS.c.payload_pointer), "null") == "null",
    pointer=PointerColumns(
        LEGACY_CLAIMS.c.payload_pointer["storage_key"].as_string(),
        LEGACY_CLAIMS.c.payload_pointer["content_sha256"].as_string(),
    ),
    writer=_write_claim,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (SOURCE,)


def dropped_claim_source() -> ColumnSource:
    """Return the claim source as the verify sees it once the inline column is gone: it keeps its pointers and no rows pend (D-42)."""
    return dropped_source(SOURCE_NAME, LEGACY_CLAIMS.c.id, SOURCE.pointer)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the claim payloads and print one line; refuse with exit 3 once the inline column is gone."""
    with SessionLocal() as session:
        present = inline_column_present(session)
    if not present:
        print(refusal_message(), file=sys.stderr)
        return EXIT_REFUSED
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
