"""Copy the card text of stored translations into the title and description columns, once.

Each index row without card text is locked, and the object its ``storage_key`` names supplies the title and the
description. A row whose object is missing or invalid keeps no text and counts as skipped. A rerun fills only the
rows that are still empty, so a second run over a complete table writes nothing.

Run it with ``python -m scripts.backfill_candidate_translation_text``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.db import SessionLocal
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.errors import TranslationObjectInvalidError, TranslationObjectMissingError
from app.features.translation.repositories.translation import TranslationRepository, write_card_text
from app.shared.object_store import ObjectStore
from app.shared.object_store.provider import require_object_store
from sqlalchemy.orm import Session

from scripts.backfill_common import DEFAULT_BATCH_SIZE

CardKey = tuple[UUID, str]
"""The ``(candidate, locale)`` key of one index row."""


@dataclass(slots=True)
class BackfillReport:
    """How many rows received their card text, and how many were skipped because their object could not be read."""

    written: int = 0
    skipped: int = 0


@dataclass(slots=True, frozen=True)
class _RowFiller:
    """Fill the card text of index rows: the repository that locks them and the reader of their objects."""

    repo: TranslationRepository
    reader: TranslationStore

    def fill_batch(self, keys: Sequence[CardKey], report: BackfillReport) -> None:
        """Fill every row named by ``keys``, in order."""
        for key in keys:
            self.fill(key, report)

    def fill(self, key: CardKey, report: BackfillReport) -> None:
        """Fill one row under its lock, unless a machine write filled it first or its object cannot be read."""
        row = self.repo.locked_row(*key)
        if row is None or row.title is not None:
            return
        try:
            payload = self.reader.read(row.storage_key)
        except (TranslationObjectMissingError, TranslationObjectInvalidError):
            report.skipped += 1
            return
        write_card_text(row, payload)
        report.written += 1


def run_backfill(session: Session, store: ObjectStore, batch_size: int = DEFAULT_BATCH_SIZE) -> BackfillReport:
    """Fill the card text of every index row that has none, committing one batch of rows at a time."""
    repo = TranslationRepository(session)
    filler = _RowFiller(repo, TranslationStore(store))
    report = BackfillReport()
    after: CardKey | None = None
    while keys := repo.card_text_gap(after, batch_size):
        filler.fill_batch(keys, report)
        session.commit()
        after = keys[-1]
    return report


def format_report(report: BackfillReport) -> str:
    """Return the run as one line of counts."""
    return f"written={report.written} skipped={report.skipped}"


def main() -> int:
    """Run the backfill against the configured database and object store, and print its report."""
    with SessionLocal() as session:
        report = run_backfill(session, require_object_store())
    print(format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
