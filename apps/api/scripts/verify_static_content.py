"""Verify that every static pointer resolves to a blob with the pointer's hash, before any contract step (INV-1, INV-4)."""

from __future__ import annotations

from dataclasses import dataclass

from app.shared.object_store import ObjectStore
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource
from scripts.backfill_static_catalogue import SOURCES as CATALOGUE_SOURCES
from scripts.backfill_static_claims import SOURCES as CLAIM_SOURCES
from scripts.backfill_static_documents import SOURCES as DOCUMENT_SOURCES
from scripts.backfill_static_excerpts import SOURCES as EXCERPT_SOURCES
from scripts.backfill_static_resolution import SOURCES as RESOLUTION_SOURCES
from scripts.backfill_static_search import SOURCES as SEARCH_SOURCES

ALL_SOURCES: tuple[ColumnSource, ...] = (
    *CATALOGUE_SOURCES,
    *CLAIM_SOURCES,
    *RESOLUTION_SOURCES,
    *SEARCH_SOURCES,
    *EXCERPT_SOURCES,
    *DOCUMENT_SOURCES,
)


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


def all_ok(checks: tuple[PointerCheck, ...] | list[PointerCheck]) -> bool:
    """Return whether every check passes."""
    return all(check.ok for check in checks)


def verify_source(session: Session, store: ObjectStore, source: ColumnSource) -> PointerCheck:
    """Stub until the green change: checks the pointers of one column."""
    return PointerCheck(source.name)


def verify_all(session: Session, store: ObjectStore, sources: tuple[ColumnSource, ...]) -> tuple[PointerCheck, ...]:
    """Stub until the green change: checks every source."""
    return ()
