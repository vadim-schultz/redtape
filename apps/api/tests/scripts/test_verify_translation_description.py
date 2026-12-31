"""The pre-drop verifier of the translated description: a matching blob passes, a mismatch and a missing blob are counted (S16, D-47)."""

from __future__ import annotations

import pytest
from app.features.translation.adapters.translation_store import TranslationStore
from app.features.translation.domain.translation_payload import TranslationPayload
from app.models.translation import TranslationSource
from app.shared.object_store import ObjectStore, ObjectStoreUnavailableError
from scripts.verify_translation_description import EXIT_UNREADABLE, format_report, verify
from sqlalchemy import text
from sqlalchemy.orm import Session

from scripts import verify_translation_description as verifier
from search_support import BundleServingStore
from translation_support import stored_row, unit_candidate, unit_hash

INLINE_DESCRIPTION = "Kimlik getirin"
MISSING_KEY = "translations/v1/missing/card/none.json"


def _pre_drop_schema(session: Session) -> None:
    """Add the inline description column back, as the database has it before the contract revision drops it."""
    session.execute(text("ALTER TABLE candidate_translation ADD COLUMN IF NOT EXISTS description text"))


def _index_row(session: Session, title: str, inline: str | None, store: BundleServingStore, blob: str | None) -> None:
    """Index one Turkish translation whose inline description is ``inline`` and whose object holds ``blob``.

    A ``blob`` of ``None`` writes no object, so the pointer names a missing one.
    """
    candidate = unit_candidate(session, title)
    if blob is None:
        key = MISSING_KEY
    else:
        payload = TranslationPayload(
            locale="tr",
            title=title,
            description=blob,
            source_hash=unit_hash(session, candidate),
            source=TranslationSource.MT,
            engine="llm",
            model="qwen",
        )
        key = TranslationStore(store).write(candidate.id, payload).key
    stored_row(session, candidate, "tr", unit_hash(session, candidate), key=key)
    session.execute(
        text("UPDATE candidate_translation SET description = :text WHERE candidate_id = :id"),
        {"text": inline, "id": candidate.id},
    )


def test_a_matching_blob_gives_no_mismatch_and_no_missing_object(db_session: Session) -> None:
    """Happy path (S16, D-47): the inline text and the blob text are equal, so the report is clean."""
    _pre_drop_schema(db_session)
    store = BundleServingStore()
    _index_row(db_session, "Kindergeldantrag", INLINE_DESCRIPTION, store, INLINE_DESCRIPTION)

    report = verify(db_session, store)

    assert (report.rows, report.mismatches, report.missing) == (1, 0, 0)
    assert report.clean


def test_a_mismatch_and_a_missing_blob_are_each_counted_and_the_report_is_not_clean(db_session: Session) -> None:
    """Negative path (S16, D-47): a text that differs and a pointer with no object each count; the output is counts only."""
    _pre_drop_schema(db_session)
    store = BundleServingStore()
    _index_row(db_session, "Kindergeldantrag", INLINE_DESCRIPTION, store, INLINE_DESCRIPTION)
    _index_row(db_session, "Wohngeld", "Alter Text", store, INLINE_DESCRIPTION)
    _index_row(db_session, "Elterngeld", INLINE_DESCRIPTION, store, None)

    report = verify(db_session, store)

    assert (report.rows, report.mismatches, report.missing) == (3, 1, 1)
    assert not report.clean
    assert format_report(report) == "rows=3 mismatches=1 missing=1"


def test_an_object_that_is_not_a_payload_counts_as_missing(db_session: Session) -> None:
    """Negative path (S16, D-47, D-54): a corrupt object cannot supply the text, so it counts as missing."""
    _pre_drop_schema(db_session)
    store = BundleServingStore()
    candidate = unit_candidate(db_session, "Wohngeld")
    store.put("translations/v1/corrupt/card/bad.json", b"not json", "application/json")
    stored_row(
        db_session, candidate, "tr", unit_hash(db_session, candidate), key="translations/v1/corrupt/card/bad.json"
    )

    report = verify(db_session, store)

    assert (report.rows, report.mismatches, report.missing) == (1, 0, 1)


def test_an_unconfigured_store_exits_unreadable_and_prints_no_connection_detail(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (S16, D-47): with no object store the script exits 2 and prints a fixed line, no DSN and no key."""

    def unconfigured() -> ObjectStore:
        raise ObjectStoreUnavailableError("Object store is not configured")

    monkeypatch.setattr(verifier, "require_object_store", unconfigured)

    assert verifier.main() == EXIT_UNREADABLE
    output = capsys.readouterr().out
    assert output == "error: the object store could not be read; no counts\n"
    assert "postgresql" not in output and "@" not in output
