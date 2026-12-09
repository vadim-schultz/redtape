"""Backfill of the card text columns from stored translation objects: copied once, and skipped when unreadable."""

from __future__ import annotations

from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.translation_payload import TranslationPayload
from app.models.discovery import DiscoveryDocumentCandidate
from app.models.translation import CandidateTranslation, TranslationSource
from app.shared.object_store import InMemoryObjectStore
from scripts.backfill_candidate_translation_text import run_backfill
from sqlalchemy import select
from sqlalchemy.orm import Session

from translation_support import stored_row, unit_candidate, unit_hash


def _stored_translation(
    session: Session, backend: InMemoryObjectStore, candidate: DiscoveryDocumentCandidate, title: str, description: str
) -> None:
    """Write a machine translation object of ``candidate`` into ``backend`` and index it in ``session``."""
    source_hash = unit_hash(session, candidate)
    payload = TranslationPayload(
        locale="en",
        title=title,
        description=description,
        source_hash=source_hash,
        source=TranslationSource.MT,
        engine="llm",
        model="qwen",
    )
    stored = TranslationStore(backend).write(candidate.id, payload)
    stored_row(session, candidate, "en", source_hash, key=stored.key)


def _card_text(session: Session, candidate: DiscoveryDocumentCandidate) -> tuple[str | None, str | None]:
    """Return the title and description columns of the translation row of ``candidate``."""
    stmt = select(CandidateTranslation.title, CandidateTranslation.description).where(
        CandidateTranslation.candidate_id == candidate.id
    )
    row = session.execute(stmt).one()
    return row.title, row.description


def test_backfill_copies_text_from_storage(db_session: Session) -> None:
    candidate = unit_candidate(db_session)
    backend = InMemoryObjectStore()
    _stored_translation(db_session, backend, candidate, "Child benefit application", "Please bring your ID")

    report = run_backfill(db_session, backend)

    assert (report.written, report.skipped) == (1, 0)
    assert _card_text(db_session, candidate) == ("Child benefit application", "Please bring your ID")


def test_backfill_is_idempotent_and_skips_missing_objects(db_session: Session) -> None:
    filled = unit_candidate(db_session, "Kindergeldantrag")
    unreadable = unit_candidate(db_session, "Wohngeld")
    backend = InMemoryObjectStore()
    _stored_translation(db_session, backend, filled, "Child benefit application", "Please bring your ID")
    stored_row(db_session, unreadable, "en", unit_hash(db_session, unreadable), key="k/missing.json")

    first = run_backfill(db_session, backend)
    second = run_backfill(db_session, backend)

    assert (first.written, first.skipped) == (1, 1)
    assert (second.written, second.skipped) == (0, 1)
    assert _card_text(db_session, filled) == ("Child benefit application", "Please bring your ID")
    assert _card_text(db_session, unreadable) == (None, None)
