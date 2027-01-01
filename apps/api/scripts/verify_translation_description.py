"""Verify that each translated description object equals its inline description, before the contract drop (S16, D-47).

The check is read-only. It selects the index rows in pages and reads each object once. It prints counts only: the rows
checked, the mismatches and the missing objects. An object that is absent or is not a payload counts as missing. The
script exits 0 only when both counts are zero. It never prints a connection string, a key or a body.

Run it with ``python -m scripts.verify_translation_description``, against the database and object store named in the
environment. Run it before the contract revision drops the inline column.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple
from uuid import UUID

from app.db import SessionLocal
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.errors import TranslationObjectInvalidError, TranslationObjectMissingError
from app.shared.object_store import ObjectStore, ObjectStoreError
from app.shared.object_store.provider import require_object_store
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

PAGE_SIZE = 500
"""Index rows read per page; each page is one statement, and the objects are read row by row."""

EXIT_CLEAN = 0
EXIT_MISMATCH = 1
EXIT_UNREADABLE = 2
"""Exit codes: both counts zero, a count above zero, and a database or object store that could not be read."""

_PAGE = text(
    """
    SELECT candidate_id, locale, storage_key, description
    FROM candidate_translation
    WHERE CAST(:after_id AS uuid) IS NULL OR (candidate_id, locale) > (CAST(:after_id AS uuid), :after_locale)
    ORDER BY candidate_id, locale
    LIMIT :limit
    """
)
"""One page of index rows after the keyset ``(after_id, after_locale)``; the first page has no keyset."""


class _Pointer(NamedTuple):
    """One index row: its key, its object's storage key and the inline description the row still holds."""

    candidate_id: UUID
    locale: str
    storage_key: str
    description: str | None


@dataclass(slots=True)
class VerifyReport:
    """How many rows were checked, how many objects differ from the inline text, and how many objects are missing."""

    rows: int = 0
    mismatches: int = 0
    missing: int = 0

    @property
    def clean(self) -> bool:
        """Return whether no object differs and no object is missing."""
        return self.mismatches == 0 and self.missing == 0


def format_report(report: VerifyReport) -> str:
    """Return the report as one line of counts."""
    return f"rows={report.rows} mismatches={report.mismatches} missing={report.missing}"


def verify(session: Session, store: ObjectStore) -> VerifyReport:
    """Check every index row of ``session`` against its object in ``store`` and return the counts."""
    report = VerifyReport()
    reader = TranslationStore(store)
    after: tuple[UUID, str] | None = None
    while page := _page(session, after):
        for pointer in page:
            _check(reader, pointer, report)
        after = (page[-1].candidate_id, page[-1].locale)
    return report


def _page(session: Session, after: tuple[UUID, str] | None) -> list[_Pointer]:
    """Return the next page of index rows after ``after``, in key order."""
    after_id, after_locale = after if after is not None else (None, "")
    rows = session.execute(_PAGE, {"after_id": after_id, "after_locale": after_locale, "limit": PAGE_SIZE})
    return [_Pointer(*row) for row in rows]


def _check(reader: TranslationStore, pointer: _Pointer, report: VerifyReport) -> None:
    """Count one row: a missing or unreadable object is missing, and a text that differs from the inline one mismatches."""
    report.rows += 1
    try:
        blob_text = reader.read(pointer.storage_key).description
    except (TranslationObjectMissingError, TranslationObjectInvalidError):
        report.missing += 1
        return
    if (pointer.description or "") != blob_text:
        report.mismatches += 1


def main() -> int:
    """Run the check against the configured database and object store, and print the counts."""
    try:
        with SessionLocal() as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            report = verify(session, require_object_store())
    except ObjectStoreError:
        print("error: the object store could not be read; no counts")
        return EXIT_UNREADABLE
    except SQLAlchemyError:
        print("error: the database could not be read; no counts")
        return EXIT_UNREADABLE
    print(format_report(report))
    return EXIT_CLEAN if report.clean else EXIT_MISMATCH


if __name__ == "__main__":
    raise SystemExit(main())
