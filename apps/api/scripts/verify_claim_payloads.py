"""Read-only check of the claim payloads before the S17 drop: every pointer resolves, and each blob equals its inline payload.

The check counts. It prints counts only, never a key, a connection string or a payload. It exits 0 when every count
that must be zero is zero (D-51, D-52), 1 when one is not, and 3 when the inline column is already gone (D-42).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from app.db import SessionLocal
from app.features.discovery.domain.pipeline import EMIT_CLAIM_KINDS, claim_emit_resolvable
from app.models.discovery import DiscoveryClaimKind
from app.schema.discovery.claim_payloads import pointer_from_column
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.object_store.provider import require_object_store
from app.shared.static_content import StaticContentPointer, content_sha256
from pydantic import JsonValue, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.backfill_common import EXIT_REFUSED
from scripts.backfill_static_claims import LEGACY_CLAIMS, inline_column_present, refusal_message

_JSON_VALUE: Final[TypeAdapter[JsonValue]] = TypeAdapter(JsonValue)

BATCH_SIZE: Final = 500
"""Rows read per keyset page, so the verify holds one page in memory at a time."""


@dataclass(frozen=True, slots=True)
class ClaimVerification:
    """Counts of one verify pass over the claim rows; ``ok`` when every count that must be zero is zero."""

    claims: int = 0
    pointed: int = 0
    null_pointer: int = 0
    missing_blob: int = 0
    hash_mismatch: int = 0
    inline_mismatch: int = 0
    stage_mismatch: int = 0

    def __add__(self, other: ClaimVerification) -> ClaimVerification:
        """Return the counts of both passes added together."""
        return ClaimVerification(
            claims=self.claims + other.claims,
            pointed=self.pointed + other.pointed,
            null_pointer=self.null_pointer + other.null_pointer,
            missing_blob=self.missing_blob + other.missing_blob,
            hash_mismatch=self.hash_mismatch + other.hash_mismatch,
            inline_mismatch=self.inline_mismatch + other.inline_mismatch,
            stage_mismatch=self.stage_mismatch + other.stage_mismatch,
        )

    @property
    def ok(self) -> bool:
        """Return whether no row failed a check."""
        return not (
            self.null_pointer or self.missing_blob or self.hash_mismatch or self.inline_mismatch or self.stage_mismatch
        )


def _read_blob(store: ObjectStore, storage_key: str) -> bytes | None:
    """Return the bytes at ``storage_key``, or ``None`` when the blob is missing."""
    try:
        return store.get(storage_key)
    except ObjectNotFoundError:
        return None


def _content_outcome(kind: DiscoveryClaimKind, inline: dict[str, object], blob: JsonValue) -> ClaimVerification:
    """Return the counts that compare the blob with the inline payload; an empty inline payload has nothing to compare."""
    if not inline:
        return ClaimVerification()
    if not isinstance(blob, dict) or blob != inline:
        return ClaimVerification(inline_mismatch=1)
    return _stage_outcome(kind, inline, {str(key): value for key, value in blob.items()})


def _stage_outcome(kind: DiscoveryClaimKind, inline: dict[str, object], blob: dict[str, object]) -> ClaimVerification:
    """Return a stage mismatch when an emit kind resolves differently from its blob and from its inline payload (D-53)."""
    if kind not in EMIT_CLAIM_KINDS:
        return ClaimVerification()
    if claim_emit_resolvable(kind, blob) == claim_emit_resolvable(kind, inline):
        return ClaimVerification()
    return ClaimVerification(stage_mismatch=1)


def _pointed_outcome(
    store: ObjectStore, kind: DiscoveryClaimKind, inline: dict[str, object], pointer: StaticContentPointer
) -> ClaimVerification:
    """Return the counts of one pointed row: a missing blob, a blob whose bytes do not hash to the pointer, or the content check."""
    body = _read_blob(store, pointer.storage_key)
    if body is None:
        return ClaimVerification(missing_blob=1)
    if content_sha256(body) != pointer.content_sha256:
        return ClaimVerification(hash_mismatch=1)
    return _content_outcome(kind, inline, _JSON_VALUE.validate_json(body))


def verify_row(
    store: ObjectStore,
    kind: DiscoveryClaimKind,
    inline: dict[str, object],
    pointer_value: dict[str, object] | None,
) -> ClaimVerification:
    """Return the counts of one claim row; a row with no pointer counts as null_pointer (D-52)."""
    pointer = pointer_from_column(pointer_value)
    if pointer is None:
        return ClaimVerification(claims=1, null_pointer=1)
    return ClaimVerification(claims=1, pointed=1) + _pointed_outcome(store, kind, inline, pointer)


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
