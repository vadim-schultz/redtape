"""Dependency providers for the translation enqueuers, built on the procedure page reads they are given."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.features.translation.services.enqueue import TranslationEnqueuer
from app.features.translation.services.snapshot_enqueue import SnapshotEnqueuer, SnapshotPageReads
from app.shared.object_store.http import InjectedObjectStore


def provide_snapshot_enqueuer(session: Session, procedure_page_reads: SnapshotPageReads) -> SnapshotEnqueuer:
    """Build the snapshot enqueuer on the request session and the procedure page reads."""
    return SnapshotEnqueuer(session, pages=procedure_page_reads)


def provide_translation_enqueuer(
    session: Session, procedure_page_reads: SnapshotPageReads, object_store: InjectedObjectStore
) -> TranslationEnqueuer:
    """Build the translation enqueuer on the request session, the procedure page reads and the metered store."""
    return TranslationEnqueuer(session, pages=procedure_page_reads, object_store=object_store)
