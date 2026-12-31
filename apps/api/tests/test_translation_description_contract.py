"""The contract revision drops the inline translated description; the title and the pointer stay (S16, D-37, INV-6, INV-7)."""

from __future__ import annotations

import pytest

from test_discovery_staging_migration_retry import (
    _fresh_database,
    _run_alembic,
)
from test_static_contract import _columns_of, check_contract_module

TABLE = "candidate_translation"
KEPT_COLUMNS = (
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
)


def test_upgrade_to_head_drops_the_description_and_keeps_the_title_and_the_pointer() -> None:
    """Happy path (S16, INV-6): after the upgrade, the row has no description column and keeps title and pointer."""
    with _fresh_database() as database_url:
        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode == 0, result.stdout + result.stderr
        columns = _columns_of(database_url, TABLE)
        assert "description" not in columns
        assert set(KEPT_COLUMNS) <= columns


def test_a_reader_naming_the_description_column_fails_the_contract_walk() -> None:
    """Negative path (S16, INV-7): a module that reads ``CandidateTranslation.description`` fails the walk."""
    fixture = "def read(_session):\n    return CandidateTranslation.description\n"

    with pytest.raises(AssertionError, match="description"):
        check_contract_module(fixture, origin="features/fixture.py")
