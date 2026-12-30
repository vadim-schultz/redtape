"""The budget ledger table stays through Release 1 and is dropped only by N6 (N-33)."""

from __future__ import annotations

import uuid

import psycopg
import pytest

from test_discovery_staging_migration_retry import (
    _fresh_database,
    _psycopg_dsn,
    _run_alembic,
    _table_exists,
)

LAST_REVISION_BEFORE_N2 = "20261218_static_excerpt_bundle"


def _insert_ledger_row(database_url: str, period: str, resource: str) -> None:
    """Write one usage row into ``discovery_budget_ledger`` as the old code did."""
    with psycopg.connect(_psycopg_dsn(database_url), autocommit=True) as conn:
        conn.execute(
            "INSERT INTO discovery_budget_ledger (id, period, resource) VALUES (%s, %s, %s)",
            (uuid.uuid4(), period, resource),
        )


def _ledger_row_count(database_url: str) -> int:
    """Return how many rows ``discovery_budget_ledger`` holds."""
    with psycopg.connect(_psycopg_dsn(database_url)) as conn:
        row = conn.execute("SELECT count(*) FROM discovery_budget_ledger").fetchone()
    assert row is not None
    return int(row[0])


def test_upgrade_head_keeps_budget_ledger_rows() -> None:
    """Happy path (N-33): a row written before head is still there at head, and the table exists."""
    with _fresh_database() as database_url:
        assert _run_alembic(database_url, "upgrade", LAST_REVISION_BEFORE_N2).returncode == 0
        _insert_ledger_row(database_url, "2026-12", "r2_class_a")

        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode == 0, result.stdout + result.stderr
        assert _table_exists(database_url, "discovery_budget_ledger")
        assert _ledger_row_count(database_url) == 1


def test_the_kept_ledger_table_still_rejects_a_duplicate_period_and_resource() -> None:
    """Negative path (N-33): at head the table keeps its unique key, so a second row for one period and resource fails."""
    with _fresh_database() as database_url:
        assert _run_alembic(database_url, "upgrade", "head").returncode == 0
        assert _table_exists(database_url, "discovery_budget_ledger")
        _insert_ledger_row(database_url, "2026-12", "r2_class_a")

        with pytest.raises(psycopg.errors.UniqueViolation):
            _insert_ledger_row(database_url, "2026-12", "r2_class_a")
