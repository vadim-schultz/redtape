"""The claim backfill walks every inline claim kind, writes blob then pointer, and refuses once the inline column is gone (S9, S17, D-42)."""

from __future__ import annotations

import uuid
from contextlib import nullcontext

import pytest
from app.models.discovery import DiscoveryClaimKind
from app.shared.object_store import InMemoryObjectStore
from app.shared.static_content import canonical_json, content_sha256
from scripts.backfill_common import EXIT_REFUSED, WalkOptions, walk_source
from scripts.backfill_static_claims import SOURCE as CLAIM_SOURCE
from scripts.backfill_static_claims import SOURCE_NAME, main
from scripts.verify_static_content import live_sources, verify_source
from sqlalchemy import text
from sqlalchemy.orm import Session

from backfill_claim_support import add_inline_claim, add_metadata_claim, claim_storage_key

NEW_DOCUMENT_PAYLOAD = {"title_i18n": {"de": "Ausweis"}, "official_url": "https://example.gov/doc"}
NEW_REQUIREMENT_PAYLOAD = {"parent_document_id": str(uuid.uuid4()), "required_document_id": str(uuid.uuid4())}


class CappedStore(InMemoryObjectStore):
    """Accepts ``allowed`` puts and then refuses the rest, as the monthly R2 cap does."""

    def __init__(self, allowed: int) -> None:
        """Start empty with ``allowed`` puts to accept."""
        super().__init__()
        self.allowed = allowed
        self.puts = 0

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store the object, or refuse once the cap is reached."""
        from app.shared.object_store import ObjectStoreUnavailableError

        if self.puts >= self.allowed:
            raise ObjectStoreUnavailableError("object store refused the call")
        self.puts += 1
        super().put(key, data, content_type)


def _seed_every_kind(db_session: Session) -> list[uuid.UUID]:
    """Add one inline claim of each kind, all with no pointer, and return their ids."""
    return [
        add_inline_claim(db_session, kind=DiscoveryClaimKind.METADATA, payload={"kurztext": "Kurz"}).id,
        add_inline_claim(db_session, kind=DiscoveryClaimKind.NEW_DOCUMENT, payload=NEW_DOCUMENT_PAYLOAD).id,
        add_inline_claim(db_session, kind=DiscoveryClaimKind.NEW_REQUIREMENT, payload=NEW_REQUIREMENT_PAYLOAD).id,
    ]


def _wire(monkeypatch: pytest.MonkeyPatch, session: Session, store: InMemoryObjectStore) -> None:
    """Point the backfill at the test session and the test store, as the other backfill tests do."""
    monkeypatch.setattr("scripts.backfill_static_claims.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.SessionLocal", lambda: nullcontext(session))
    monkeypatch.setattr("scripts.backfill_common.get_object_store", lambda: store)


def test_dry_run_counts_inline_claims_of_every_kind_and_writes_nothing(db_session: Session) -> None:
    """Happy path (S17): a dry run counts the inline claims of all three kinds and makes no put."""
    _seed_every_kind(db_session)
    store = InMemoryObjectStore()

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions(dry_run=True))

    assert report.pending == 3
    assert store.stored_keys() == []


def test_real_run_writes_a_blob_that_hashes_to_each_inline_payload(db_session: Session) -> None:
    """Happy path (S17, D-51): every inline claim gets a blob whose hash is its payload's hash, then its pointer."""
    ids = _seed_every_kind(db_session)
    store = InMemoryObjectStore()

    report = walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())

    assert (report.processed, report.pending) == (3, 0)
    payloads = [{"kurztext": "Kurz"}, NEW_DOCUMENT_PAYLOAD, NEW_REQUIREMENT_PAYLOAD]
    for claim_id, payload in zip(ids, payloads, strict=True):
        key = claim_storage_key(db_session, claim_id)
        assert key is not None
        assert store.get(key) == canonical_json(payload)
        digest = db_session.scalar(
            text("SELECT payload_pointer->>'content_sha256' FROM discovery_claim WHERE id = :id"), {"id": claim_id}
        )
        assert digest == content_sha256(canonical_json(payload))


def test_main_refuses_once_the_inline_column_is_dropped(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (D-42, S17): after the drop, the backfill exits 3, names the source, and writes nothing."""
    claim = add_metadata_claim(db_session)
    db_session.execute(text("ALTER TABLE discovery_claim DROP COLUMN payload"))
    store = InMemoryObjectStore()
    _wire(monkeypatch, db_session, store)

    status = main([])

    assert status == EXIT_REFUSED
    assert "discovery_claim.payload" in capsys.readouterr().err
    assert store.stored_keys() == []
    assert (
        db_session.scalar(text("SELECT payload_pointer FROM discovery_claim WHERE id = :id"), {"id": claim.id}) is None
    )


def test_verify_static_content_keeps_the_claim_pointers_after_the_drop(db_session: Session) -> None:
    """Happy path (D-42, S17): after the drop, the S9 verify holds the claim source as dropped and still resolves its pointers."""
    store = InMemoryObjectStore()
    add_inline_claim(db_session, kind=DiscoveryClaimKind.METADATA, payload={"kurztext": "Kurz"})
    walk_source(db_session, CLAIM_SOURCE, store, WalkOptions())
    db_session.execute(text("ALTER TABLE discovery_claim DROP COLUMN payload"))

    sources = live_sources(db_session)
    [check] = [verify_source(db_session, store, source) for source in sources if source.name == SOURCE_NAME]

    assert (check.pointers, check.unpointed, check.ok) == (1, 0, True)


def test_main_exits_two_at_the_store_cap_and_names_the_resume_id(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path (S9, S17): a store refusal stops the run with exit 2, and the output names the id to resume after."""
    _seed_every_kind(db_session)
    store = CappedStore(allowed=1)
    _wire(monkeypatch, db_session, store)

    status = main(["--batch-size", "1"])

    out = capsys.readouterr().out
    assert status == 2
    assert "stopped=object_store_unavailable" in out
    assert "resume with --after" in out
    assert store.puts == 1
