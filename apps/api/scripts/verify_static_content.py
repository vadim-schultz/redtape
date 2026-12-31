"""Verify that every static pointer resolves to a blob with the pointer's hash, before any contract step (INV-1, INV-4).

The command reads each pointer of each moved column, checks its blob through the object store port, and counts the
rows that still lack a pointer. It exits 1 on any missing blob, hash mismatch or unpointed row.
"""

from __future__ import annotations

import enum
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from app.db import SessionLocal
from app.shared.object_store import ObjectNotFoundError, ObjectStore
from app.shared.object_store.provider import require_object_store
from app.shared.static_content import content_sha256
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, pending_count
from scripts.backfill_static_catalogue import SOURCES as CATALOGUE_SOURCES
from scripts.backfill_static_claims import SOURCE as CLAIM_SOURCE
from scripts.backfill_static_claims import dropped_claim_source, inline_column_present
from scripts.backfill_static_documents import SOURCES as DOCUMENT_SOURCES
from scripts.backfill_static_excerpts import SOURCES as EXCERPT_SOURCES
from scripts.backfill_static_resolution import SOURCES as RESOLUTION_SOURCES
from scripts.backfill_static_search import SOURCES as SEARCH_SOURCES

ALL_SOURCES: Final[tuple[ColumnSource, ...]] = (
    *CATALOGUE_SOURCES,
    CLAIM_SOURCE,
    *RESOLUTION_SOURCES,
    *SEARCH_SOURCES,
    *EXCERPT_SOURCES,
    *DOCUMENT_SOURCES,
)


class _BlobState(enum.Enum):
    """Whether the blob of one pointer resolves."""

    OK = "ok"
    MISSING = "missing"
    MISMATCHED = "mismatched"


@dataclass(frozen=True, slots=True)
class PointerCheck:
    """The result of checking one moved column: its pointers, and the ones with no blob, a wrong hash or no pointer."""

    name: str
    pointers: int = 0
    missing: int = 0
    mismatched: int = 0
    unpointed: int = 0

    @property
    def ok(self) -> bool:
        """Return whether every pointer resolves and every row has one."""
        return self.missing == 0 and self.mismatched == 0 and self.unpointed == 0


def all_ok(checks: Sequence[PointerCheck]) -> bool:
    """Return whether every check passes."""
    return all(check.ok for check in checks)


def _blob_state(store: ObjectStore, key: str, digest: str | None) -> _BlobState:
    """Return whether the blob at ``key`` exists and hashes to ``digest``."""
    try:
        body = store.get(key)
    except ObjectNotFoundError:
        return _BlobState.MISSING
    return _BlobState.OK if content_sha256(body) == digest else _BlobState.MISMATCHED


def verify_source(session: Session, store: ObjectStore, source: ColumnSource) -> PointerCheck:
    """Check every pointer of ``source`` against ``store`` and count the rows of ``source`` that lack one."""
    columns = source.pointer
    rows = session.execute(select(columns.storage_key, columns.sha256).where(columns.storage_key.is_not(None))).all()
    states = Counter(_blob_state(store, key, digest) for key, digest in rows if key is not None)
    return PointerCheck(
        name=source.name,
        pointers=len(rows),
        missing=states[_BlobState.MISSING],
        mismatched=states[_BlobState.MISMATCHED],
        unpointed=pending_count(session, source),
    )


def verify_all(session: Session, store: ObjectStore, sources: Sequence[ColumnSource]) -> tuple[PointerCheck, ...]:
    """Return the check of each source, in order."""
    return tuple(verify_source(session, store, source) for source in sources)


def format_check(check: PointerCheck) -> str:
    """Return one line for ``check``: its counts and whether it passes."""
    verdict = "ok" if check.ok else "FAIL"
    return (
        f"{check.name} pointers={check.pointers} missing_blob={check.missing} "
        f"hash_mismatch={check.mismatched} unpointed={check.unpointed} {verdict}"
    )


def live_sources(session: Session) -> tuple[ColumnSource, ...]:
    """Return ``ALL_SOURCES``, with the claim source held as dropped once S17 has dropped its inline column (D-42)."""
    if inline_column_present(session):
        return ALL_SOURCES
    return tuple(dropped_claim_source() if source is CLAIM_SOURCE else source for source in ALL_SOURCES)


def main() -> int:
    """Check every moved column, print one line each, and return 1 when any check fails."""
    with SessionLocal() as session:
        checks = verify_all(session, require_object_store(), live_sources(session))
    for check in checks:
        print(format_check(check))
    return 0 if all_ok(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
