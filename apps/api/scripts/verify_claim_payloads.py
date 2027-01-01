"""Read-only verify of the claim payloads before the S17 drop: every pointer resolves, and each blob equals its inline payload.

The check counts. It prints counts only, never a key, a connection string or a payload. It exits 0 when every count
that must be zero is zero (D-51, D-52), 1 when one is not, and 3 when the inline column is already gone (D-42).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import Final
from uuid import UUID

from app.db import SessionLocal
from app.models.discovery import DiscoveryClaimKind
from app.shared.object_store import ObjectStore
from app.shared.object_store.provider import require_object_store
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.backfill_common import EXIT_REFUSED
from scripts.backfill_static_claims import LEGACY_CLAIMS, inline_column_present, refusal_message
from scripts.claim_payload_checks import ClaimVerification, verify_row

BATCH_SIZE: Final = 500
"""Rows read per keyset page, so the verify holds one page in memory at a time."""


ClaimRow = tuple[UUID, str, dict[str, object], dict[str, object] | None]
"""One claim row as the verify reads it: id, kind, inline payload and pointer."""


def _page(session: Session, after: UUID | None) -> list[ClaimRow]:
    """Return the next keyset page of claim rows after ``after``, in id order."""
    stmt = (
        select(LEGACY_CLAIMS.c.id, LEGACY_CLAIMS.c.kind, LEGACY_CLAIMS.c.payload, LEGACY_CLAIMS.c.payload_pointer)
        .order_by(LEGACY_CLAIMS.c.id)
        .limit(BATCH_SIZE)
    )
    if after is not None:
        stmt = stmt.where(LEGACY_CLAIMS.c.id > after)
    return [(row[0], row[1], row[2], row[3]) for row in session.execute(stmt).all()]


def _all_rows(session: Session) -> Iterator[ClaimRow]:
    """Yield every claim row in id order, one keyset page at a time."""
    after: UUID | None = None
    while page := _page(session, after):
        yield from page
        after = page[-1][0]


def verify_claims(session: Session, store: ObjectStore) -> ClaimVerification:
    """Check every claim row against ``store`` and return the summed counts; the session and the store are only read."""
    total = ClaimVerification()
    for _, kind, inline, pointer_value in _all_rows(session):
        total = total + verify_row(store, DiscoveryClaimKind(kind), inline, pointer_value)
    return total


def format_verification(result: ClaimVerification) -> str:
    """Return one line of counts and the verdict."""
    verdict = "ok" if result.ok else "FAIL"
    return (
        f"claims={result.claims} pointed={result.pointed} null_pointer={result.null_pointer} "
        f"missing_blob={result.missing_blob} hash_mismatch={result.hash_mismatch} "
        f"inline_mismatch={result.inline_mismatch} stage_mismatch={result.stage_mismatch} verdict={verdict}"
    )


def main() -> int:
    """Verify every claim row, print the counts, and return the exit status."""
    with SessionLocal() as session:
        if not inline_column_present(session):
            print(refusal_message(), file=sys.stderr)
            return EXIT_REFUSED
        result = verify_claims(session, require_object_store())
    print(format_verification(result))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
