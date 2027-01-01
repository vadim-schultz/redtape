"""Contract revisions drop only the listed columns, and no reader names a dropped column (S14, S16, INV-6, INV-7)."""

from __future__ import annotations

import ast
import uuid
from pathlib import Path

import psycopg
import pytest

from test_discovery_staging_migration_retry import (
    _fresh_database,
    _psycopg_dsn,
    _run_alembic,
)

DROPPED_COLUMNS: dict[str, tuple[str, ...]] = {
    "catalogue_service": ("raw_payload", "description_i18n"),
    "resolution_decision": ("evidence", "adjudication"),
    "candidate_search_text": ("text",),
    "discovery_candidate_mention": ("excerpt", "condition"),
    "discovery_candidate_edge": ("excerpt", "condition"),
    "document": ("description_i18n",),
    "document_requirement": ("notes_i18n",),
    "candidate_translation": ("description",),
    "discovery_claim": ("payload",),
}
"""The columns each contract revision drops, as the architecture lists them."""

KEPT_COLUMNS: dict[str, tuple[str, ...]] = {
    "catalogue_service": (
        "id",
        "steckbrief_key",
        "title_i18n",
        "raw_payload_storage_key",
        "raw_payload_sha256",
        "raw_payload_size_bytes",
        "description_storage_key",
        "description_sha256",
        "description_size_bytes",
    ),
    "resolution_decision": ("id", "raw_score", "confidence", "storage_key", "content_sha256", "size_bytes"),
    "candidate_search_text": (
        "candidate_id",
        "locale",
        "tsv_native",
        "tsv_simple",
        "content_hash",
        "text_storage_key",
        "text_content_sha256",
        "text_size_bytes",
    ),
    "discovery_candidate_mention": ("id", "candidate_id", "catalogue_service_id"),
    "discovery_candidate_edge": ("id", "parent_candidate_id", "required_candidate_id", "catalogue_service_id"),
    "document": (
        "id",
        "slug",
        "title_i18n",
        "description_storage_key",
        "description_sha256",
        "description_size_bytes",
    ),
    "document_requirement": (
        "id",
        "parent_document_id",
        "required_document_id",
        "notes_storage_key",
        "notes_sha256",
        "notes_size_bytes",
    ),
    "candidate_translation": (
        "candidate_id",
        "locale",
        "source_hash",
        "source",
        "engine",
        "model",
        "storage_key",
        "content_sha256",
        "size_bytes",
        "title",
    ),
    "discovery_claim": (
        "id",
        "discovery_entity_id",
        "kind",
        "payload_fingerprint",
        "payload_pointer",
    ),
}
"""The pointer columns and the ids that every moved table keeps after the contract."""


def _columns_of(database_url: str, table: str) -> set[str]:
    """Return the names of the columns ``table`` has in the ``public`` schema."""
    with psycopg.connect(_psycopg_dsn(database_url)) as conn:
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s",
            (table,),
        ).fetchall()
    return {str(row[0]) for row in rows}


DROPPED_ON_ANY_RECEIVER: frozenset[str] = frozenset(
    {"raw_payload", "description_i18n", "notes_i18n", "evidence", "adjudication"}
)
"""Dropped column names read as instance attributes. A read on a receiver named below is a schema or taxonomy field."""
NON_ORM_RECEIVERS: frozenset[str] = frozenset({"item", "payload", "category", "body"})
"""Receiver names that hold request schemas or taxonomy rows by convention, so their same-named fields are not columns."""
SCHEMA_RECEIVER_FIELDS: frozenset[tuple[str, str]] = frozenset({("line", "evidence")})
"""Receiver and field pairs that name a schema field which shares a dropped column's name, such as ``ItemLine.evidence``."""
MOVED_MODELS: frozenset[str] = frozenset(
    {
        "CatalogueService",
        "ResolutionDecision",
        "CandidateSearchText",
        "DiscoveryCandidateMention",
        "DiscoveryCandidateEdge",
        "Document",
        "DocumentRequirement",
        "CandidateTranslation",
        "DiscoveryClaim",
    }
)
"""The ORM classes whose dropped columns a class-level read names, such as ``CatalogueService.raw_payload``."""
CONTRACT_SCOPE: tuple[str, ...] = ("app",)
"""The tree the walk reads. Scripts and tests are outside the walk; a script that reads a dropped column is reported."""
ALL_DROPPED: frozenset[str] = frozenset(column for columns in DROPPED_COLUMNS.values() for column in columns)


def _reads_a_dropped_column(node: ast.Attribute) -> bool:
    """Return whether ``node`` reads a dropped column: a column-named field on an ORM row, or a moved model's column."""
    owner = node.value
    if isinstance(owner, ast.Name) and owner.id in MOVED_MODELS:
        return node.attr in ALL_DROPPED
    if isinstance(owner, ast.Name) and owner.id in NON_ORM_RECEIVERS:
        return False
    if isinstance(owner, ast.Name) and (owner.id, node.attr) in SCHEMA_RECEIVER_FIELDS:
        return False
    return node.attr in DROPPED_ON_ANY_RECEIVER


def check_contract_module(source: str, *, origin: str) -> None:
    """Fail when a module in ``source`` reads a dropped column, naming the column and the module ``origin``."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and _reads_a_dropped_column(node):
            raise AssertionError(f"{origin}:{node.lineno} reads dropped column {node.attr!r}")


def _walk_contract_scope(root: Path) -> list[str]:
    """Return the failures of :func:`check_contract_module` over every module of the contract scope under ``root``."""
    failures: list[str] = []
    for tree in CONTRACT_SCOPE:
        for path in sorted((root / tree).rglob("*.py")):
            try:
                check_contract_module(path.read_text(encoding="utf-8"), origin=str(path.relative_to(root)))
            except AssertionError as error:
                failures.append(str(error))
    return failures


def test_no_app_module_reads_a_dropped_column() -> None:
    """Happy path (S14, INV-7): every module of the app is free of dropped-column reads."""
    assert _walk_contract_scope(Path(__file__).resolve().parents[1]) == []


def test_contract_revision_drops_only_listed_columns() -> None:
    """Happy path (S14, INV-6): upgrading to head drops the listed columns and keeps the pointers and the ids."""
    with _fresh_database() as database_url:
        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode == 0, result.stdout + result.stderr
        for table, columns in DROPPED_COLUMNS.items():
            still_there = _columns_of(database_url, table) & set(columns)
            assert not still_there, f"{table} still has {sorted(still_there)}"
        for table, columns in KEPT_COLUMNS.items():
            missing = set(columns) - _columns_of(database_url, table)
            assert not missing, f"{table} lost {sorted(missing)}"


def test_schema_line_evidence_is_not_a_column_read() -> None:
    """Happy path (D4a): ``line.evidence`` reads the ``ItemLine`` schema field, which is not the dropped ``evidence`` column."""
    check_contract_module("def texts(line):\n    return line.evidence\n", origin="features/fixture.py")


def test_evidence_read_on_another_receiver_still_fails_contract_test() -> None:
    """Negative path (D4a): ``row.evidence`` on any other receiver still fails the walk, and the message names it."""
    with pytest.raises(AssertionError, match="evidence"):
        check_contract_module("def read(row):\n    return row.evidence\n", origin="features/fixture.py")


PRIOR_REVISION = "20261230_contract_translation"
POINTER = '{"storage_key": "claim-metadata/v1/x/y.json", "content_sha256": "00", "size_bytes": 2}'


def _seed_claim(database_url: str, *, pointer: str | None) -> None:
    """Write one claim, with its parent rows, at the revision before the drop; ``pointer`` is its payload pointer."""
    jurisdiction, service, entity, claim = (uuid.uuid4() for _ in range(4))
    with psycopg.connect(_psycopg_dsn(database_url)) as conn:
        conn.execute("INSERT INTO jurisdiction (id, kind, code) VALUES (%s, 'COUNTRY', 'ZZ')", (jurisdiction,))
        conn.execute(
            "INSERT INTO catalogue_service (id, source, external_id, jurisdiction_id, pipeline_stage) "
            "VALUES (%s, 'manual', 'residency', %s, 'T0')",
            (service, jurisdiction),
        )
        conn.execute(
            "INSERT INTO discovery_entity (id, catalogue_service_id, canonical_url) VALUES (%s, %s, 'https://example.test/a')",
            (entity, service),
        )
        conn.execute(
            "INSERT INTO discovery_claim (id, discovery_entity_id, kind, payload, payload_pointer, payload_fingerprint) "
            "VALUES (%s, %s, 'metadata', '{\"kurztext\": \"Kurz\"}'::jsonb, %s::jsonb, 'fp')",
            (claim, entity, pointer),
        )


def test_drop_runs_once_every_claim_has_a_pointer() -> None:
    """Happy path (S17, D-52): a claim with a pointer does not stop the drop, and the column is gone."""
    with _fresh_database() as database_url:
        assert _run_alembic(database_url, "upgrade", PRIOR_REVISION).returncode == 0
        _seed_claim(database_url, pointer=POINTER)

        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode == 0, result.stdout + result.stderr
        assert "payload" not in _columns_of(database_url, "discovery_claim")


def test_drop_refuses_while_a_claim_has_no_pointer() -> None:
    """Negative path (S17, D-52): a claim with no pointer stops the drop, the message names the count, the column stays."""
    with _fresh_database() as database_url:
        assert _run_alembic(database_url, "upgrade", PRIOR_REVISION).returncode == 0
        _seed_claim(database_url, pointer=None)

        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode != 0
        assert "1 row(s) have no payload pointer" in result.stdout + result.stderr
        assert "payload" in _columns_of(database_url, "discovery_claim")


def test_reader_naming_claim_payload_column_fails_contract_walk() -> None:
    """Negative path (S17, INV-7): a module that reads ``DiscoveryClaim.payload`` fails the walk, and the message names it."""
    fixture = "def read():\n    return DiscoveryClaim.payload\n"
    with pytest.raises(AssertionError, match="reads dropped column 'payload'"):
        check_contract_module(fixture, origin="features/fixture.py")


def test_reader_naming_dropped_column_fails_contract_test() -> None:
    """Negative path (S14, INV-7): a module that reads a dropped column fails the walk, and the message names it."""
    fixture = "def read(row):\n    return row.raw_payload\n"
    with pytest.raises(AssertionError, match="raw_payload"):
        check_contract_module(fixture, origin="features/fixture.py")
