"""Contract revisions drop only the listed columns, and no reader names a dropped column (S14, INV-6, INV-7)."""

from __future__ import annotations

import psycopg
import pytest

from test_discovery_staging_migration_retry import (
    _fresh_database,
    _psycopg_dsn,
    _run_alembic,
)

DROPPED_COLUMNS: dict[str, tuple[str, ...]] = {
    "catalogue_service": ("raw_payload", "description_i18n"),
    "discovery_claim": ("payload",),
    "resolution_decision": ("evidence", "adjudication"),
    "candidate_search_text": ("text",),
    "discovery_candidate_mention": ("excerpt", "condition"),
    "discovery_candidate_edge": ("excerpt", "condition"),
    "document": ("description_i18n",),
    "document_requirement": ("notes_i18n",),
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
    "discovery_claim": ("id", "kind", "confidence", "payload_pointer"),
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


def check_contract_module(source: str, *, origin: str) -> None:
    """Fail when a module in ``source`` reads a dropped column, naming the column. Not implemented yet."""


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


def test_reader_naming_dropped_column_fails_contract_test() -> None:
    """Negative path (S14, INV-7): a module that reads a dropped column fails the walk, and the message names it."""
    fixture = "def read(row):\n    return row.raw_payload\n"
    with pytest.raises(AssertionError, match="raw_payload"):
        check_contract_module(fixture, origin="features/fixture.py")
