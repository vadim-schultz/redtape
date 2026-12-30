"""Static sweep prefixes: every static kind in use is swept, and each prefix has a pointer source that keeps its live keys."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.features.discovery.domain.excerpt_bundle import EXCERPT_BUNDLE_KIND
from app.features.discovery.services import catalogue_upsert, claim_drafts
from app.features.documents.services import promotion
from app.features.resolution.services.decisions import DECISION_BLOB_KIND
from app.features.search.services.search import SEARCH_TEXT_KIND
from app.models.discovery import (
    DiscoveryArtifact,
    DiscoveryArtifactKind,
    DiscoveryClaim,
    DiscoveryClaimKind,
    DiscoveryEntity,
)
from app.shared.static_content.sweep import STATIC_KIND_PREFIXES, StoredObject, plan_orphans
from scripts.sweep_static_content import POINTER_SOURCES, collect_references
from sqlalchemy.orm import Session

from discovery_support import _catalogue
from scripts import sweep_static_content as script

NOW = datetime(2026, 12, 17, 12, tzinfo=UTC)
GRACE = timedelta(days=7)

NEW_STATIC_PREFIXES = (
    "claim-metadata/",
    "document-description/",
    "document-notes/",
    "resolution/",
    "search/",
    "excerpt-bundle/",
)
"""The six static kinds that have live pointers and were not swept before S11b."""

STATIC_KIND_CONSTANTS = (
    claim_drafts.CLAIM_METADATA_KIND,
    promotion.DESCRIPTION_KIND,
    promotion.NOTES_KIND,
    DECISION_BLOB_KIND,
    SEARCH_TEXT_KIND,
    EXCERPT_BUNDLE_KIND,
    catalogue_upsert.PAYLOAD_KIND,
    catalogue_upsert.DESCRIPTION_KIND,
)
"""Public kind constants of the writers. Each prefix is the constant followed by a slash."""

CLAIM_KEY = "claim-metadata/v1/entity-claim/" + "c" * 64 + ".json"
ARTIFACT_KEY = "discovery/v1/svc-artifact/" + "e" * 64 + ".html"


def _listing_line(key: str, last_modified: str) -> str:
    """Return one listing line for ``key`` as the operator listing writes it."""
    return json.dumps({"key": key, "size": 3, "last_modified": last_modified})


@pytest.mark.parametrize("prefix", NEW_STATIC_PREFIXES)
def test_an_old_unreferenced_object_under_each_new_static_prefix_is_planned(prefix: str) -> None:
    """orphan sweep · an unreferenced object older than the grace period, under each new static prefix, is planned."""
    key = f"{prefix}v1/entity-1/{'0' * 64}.json"
    listing = [StoredObject(key=key, last_modified=NOW - timedelta(days=30))]

    plan = plan_orphans(listing, referenced=set(), now=NOW, grace=GRACE)

    assert plan.orphans == (key,)


def test_a_prefix_without_a_pointer_source_stops_the_sweep(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """sweep config · a static prefix that no pointer source declares stops the run before any pointer is read or deleted."""
    from app.shared.static_content.sweep import SweepConfigurationError

    path = tmp_path / "listing.jsonl"
    path.write_text(_listing_line("search/v1/entity-1/" + "0" * 64 + ".json", "2026-11-01T00:00:00Z") + "\n")
    reads: list[str] = []

    def _record_pointer_read(session: object, sources: object) -> set[str]:
        """Record that a pointer was read, then return no references."""
        reads.append("read")
        return set()

    monkeypatch.setattr(script, "POINTER_SOURCES", tuple(s for s in POINTER_SOURCES if s.prefix != "search/"))
    monkeypatch.setattr(script, "collect_references", _record_pointer_read)
    monkeypatch.setattr(script, "require_object_store", lambda: pytest.fail("store touched"))

    with pytest.raises(SweepConfigurationError, match="search/"):
        script.main(["--grace-days", "7", "--listing", str(path), "--apply"])

    assert reads == []
    assert capsys.readouterr().out == ""


def test_the_static_prefixes_match_the_kind_constants() -> None:
    """sweep prefixes · the prefix of each static kind constant is in STATIC_KIND_PREFIXES."""
    missing = [kind for kind in STATIC_KIND_CONSTANTS if f"{kind}/" not in STATIC_KIND_PREFIXES]

    assert missing == []


def _claim_with_payload_pointer(db_session: Session, storage_key: str) -> None:
    """Insert one metadata claim whose payload lives only in the blob at ``storage_key``."""
    catalogue = _catalogue(db_session, external_id="svc-claim")
    entity = DiscoveryEntity(catalogue_service_id=catalogue.id, canonical_url="https://portal.example/claim")
    db_session.add(entity)
    db_session.flush()
    db_session.add(
        DiscoveryClaim(
            discovery_entity_id=entity.id,
            kind=DiscoveryClaimKind.METADATA,
            payload={},
            payload_fingerprint="fp-claim-pointer",
            payload_pointer={"storage_key": storage_key, "content_sha256": "c" * 64, "size_bytes": 3},
        )
    )
    db_session.flush()


def test_a_claim_payload_referenced_only_by_payload_pointer_is_kept(db_session: Session) -> None:
    """claim payload · a claim whose only reference is ``payload_pointer`` keeps its old blob."""
    _claim_with_payload_pointer(db_session, CLAIM_KEY)
    listing = [StoredObject(key=CLAIM_KEY, last_modified=NOW - timedelta(days=30))]

    plan = plan_orphans(listing, collect_references(db_session, POINTER_SOURCES), now=NOW, grace=GRACE)

    assert plan.orphans == ()


@pytest.mark.parametrize("prefix", STATIC_KIND_PREFIXES)
def test_a_referenced_key_under_each_static_prefix_is_kept(prefix: str) -> None:
    """orphan sweep · a referenced key under each static prefix, discovery/ included, is never planned."""
    key = f"{prefix}v1/entity-ref/{'d' * 64}.json"
    listing = [StoredObject(key=key, last_modified=NOW - timedelta(days=30))]

    plan = plan_orphans(listing, referenced={key}, now=NOW, grace=GRACE)

    assert plan.orphans == ()


def test_an_unreferenced_discovery_artifact_row_key_is_kept(db_session: Session) -> None:
    """discovery artifact · a key that a discovery_artifact row references is kept, even when the object is old."""
    catalogue = _catalogue(db_session, external_id="svc-artifact")
    db_session.add(
        DiscoveryArtifact(
            catalogue_service_id=catalogue.id,
            kind=DiscoveryArtifactKind.HTML_SNAPSHOT,
            storage_key=ARTIFACT_KEY,
            sha256="e" * 64,
            content_type="text/html",
            byte_size=3,
            source_url="https://portal.example/artifact",
            fetched_at=NOW - timedelta(days=30),
        )
    )
    db_session.flush()
    listing = [StoredObject(key=ARTIFACT_KEY, last_modified=NOW - timedelta(days=30))]

    plan = plan_orphans(listing, collect_references(db_session, POINTER_SOURCES), now=NOW, grace=GRACE)

    assert plan.orphans == ()


DERIVED_SOURCES = {
    "document_description",
    "document_requirement_notes",
    "candidate_search_text",
    "discovery_document_candidate",
}
"""The sources whose blobs cannot be rebuilt from the database or the source, so the backup copies them (D-36)."""


def test_the_four_derived_sources_are_not_refetchable_so_the_backup_copies_them() -> None:
    """Happy path (D-36): the document, notes, search-text and excerpt-bundle sources are non-refetchable."""
    non_refetchable = {source.name for source in POINTER_SOURCES if not source.refetchable}

    assert non_refetchable >= DERIVED_SOURCES


def test_the_translation_sources_stay_refetchable_and_are_left_out_of_the_backup() -> None:
    """Negative path (D-36): the translation sources stay refetchable, so the backup does not copy them."""
    refetchable = {source.name for source in POINTER_SOURCES if source.refetchable}

    assert {"candidate_translation", "snapshot_translation"} <= refetchable
    assert not DERIVED_SOURCES & refetchable
