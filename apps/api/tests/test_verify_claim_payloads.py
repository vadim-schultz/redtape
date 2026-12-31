"""The claim payload verifier is read-only: it counts, passes a matching row, and exits non-zero on a NULL pointer, a mismatch or a missing blob (S17, D-51, D-52)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from app.features.discovery.services.claim_drafts import CLAIM_METADATA_KIND
from app.models.discovery import DiscoveryClaimKind
from app.schema.discovery.claim_payloads import pointer_column
from app.shared.object_store import InMemoryObjectStore
from app.shared.static_content import StaticContentStore
from scripts.backfill_common import EXIT_REFUSED
from scripts.verify_claim_payloads import main
from sqlalchemy import text
from sqlalchemy.orm import Session

from backfill_claim_support import add_inline_claim

NEW_DOCUMENT_PAYLOAD = {"title_i18n": {"de": "Ausweis"}, "official_url": "https://example.gov/doc"}


@contextmanager
def _session(session: Session) -> Iterator[Session]:
    yield session


def _wire(monkeypatch: pytest.MonkeyPatch, session: Session, store: InMemoryObjectStore) -> None:
    """Point the verifier at the test session and the test store."""
    monkeypatch.setattr("scripts.verify_claim_payloads.SessionLocal", lambda: _session(session))
    monkeypatch.setattr("scripts.verify_claim_payloads.require_object_store", lambda: store)


def _pointed_row(
    session: Session, store: InMemoryObjectStore, payload: dict[str, object], blob: dict[str, object]
) -> uuid.UUID:
    """Add an inline row whose pointer names a blob holding ``blob``; the row keeps ``payload`` inline."""
    pointer = StaticContentStore(store).put_json(CLAIM_METADATA_KIND, "verify", blob)
    row = add_inline_claim(
        session, kind=DiscoveryClaimKind.NEW_DOCUMENT, payload=payload, pointer=pointer_column(pointer)
    )
    return row.id


def test_matching_row_counts_as_verified_and_exits_zero(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Happy path (D-51): a row whose blob equals its inline payload passes, and the output is counts only."""
    store = InMemoryObjectStore()
    _pointed_row(db_session, store, NEW_DOCUMENT_PAYLOAD, NEW_DOCUMENT_PAYLOAD)
    _wire(monkeypatch, db_session, store)
    keys_before = store.stored_keys()

    status = main()

    out = capsys.readouterr().out
    assert status == 0
    assert "claims=1" in out and "null_pointer=0" in out and "missing_blob=0" in out
    assert "inline_mismatch=0" in out and "stage_mismatch=0" in out and "verdict=ok" in out
    assert store.stored_keys() == keys_before
    assert "postgres" not in out and "{" not in out


def test_null_pointer_row_exits_non_zero(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (D-52): a claim with no pointer is counted as null_pointer and fails the verify."""
    store = InMemoryObjectStore()
    add_inline_claim(db_session, kind=DiscoveryClaimKind.NEW_DOCUMENT, payload=NEW_DOCUMENT_PAYLOAD, pointer=None)
    _wire(monkeypatch, db_session, store)

    status = main()

    out = capsys.readouterr().out
    assert status == 1
    assert "null_pointer=1" in out and "verdict=FAIL" in out


def test_blob_that_differs_from_inline_payload_exits_non_zero(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (D-51): a blob whose content differs from the inline payload is a mismatch and fails the verify."""
    store = InMemoryObjectStore()
    _pointed_row(
        db_session,
        store,
        NEW_DOCUMENT_PAYLOAD,
        {"title_i18n": {"de": "Anderer Titel"}, "official_url": "https://example.gov/other"},
    )
    _wire(monkeypatch, db_session, store)

    status = main()

    out = capsys.readouterr().out
    assert status == 1
    assert "inline_mismatch=1" in out and "verdict=FAIL" in out


def test_pointer_without_blob_exits_non_zero(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (D-43): a pointer whose blob is gone is counted as missing_blob and fails the verify."""
    store = InMemoryObjectStore()
    row_id = _pointed_row(db_session, store, NEW_DOCUMENT_PAYLOAD, NEW_DOCUMENT_PAYLOAD)
    key = db_session.scalar(
        text("SELECT payload_pointer->>'storage_key' FROM discovery_claim WHERE id = :id"), {"id": row_id}
    )
    store.delete(key)
    _wire(monkeypatch, db_session, store)

    status = main()

    out = capsys.readouterr().out
    assert status == 1
    assert "missing_blob=1" in out and "verdict=FAIL" in out


def test_verifier_refuses_once_the_inline_column_is_dropped(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (D-42, S17): after the drop there is nothing to compare, so the verifier exits 3 and reads no blob."""
    store = InMemoryObjectStore()
    _pointed_row(db_session, store, NEW_DOCUMENT_PAYLOAD, NEW_DOCUMENT_PAYLOAD)
    db_session.execute(text("ALTER TABLE discovery_claim DROP COLUMN payload"))
    _wire(monkeypatch, db_session, store)

    status = main()

    assert status == EXIT_REFUSED
    assert "discovery_claim.payload" in capsys.readouterr().err
