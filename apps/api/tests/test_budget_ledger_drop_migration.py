"""The budget ledger table is dropped at head and restored, empty, by the downgrade (N2 loop F)."""

from __future__ import annotations

import uuid

import psycopg

from test_discovery_staging_migration_retry import (
    _fresh_database,
    _psycopg_dsn,
    _run_alembic,
    _table_exists,
)

PRE_DROP_REVISION = "20261218_static_excerpt_bundle"


def _insert_ledger_row(database_url: str) -> None:
    """Write one usage row into ``discovery_budget_ledger`` as the old code did."""
    with psycopg.connect(_psycopg_dsn(database_url), autocommit=True) as conn:
        conn.execute(
            "INSERT INTO discovery_budget_ledger (id, period, resource) VALUES (%s, '2026-12', 'r2_class_a')",
            (uuid.uuid4(),),
        )


def _ledger_row_count(database_url: str) -> int:
    """Return how many rows ``discovery_budget_ledger`` holds."""
    with psycopg.connect(_psycopg_dsn(database_url)) as conn:
        row = conn.execute("SELECT count(*) FROM discovery_budget_ledger").fetchone()
    assert row is not None
    return int(row[0])


def test_upgrade_head_leaves_no_budget_ledger_table() -> None:
    """Happy path (N2 loop F): upgrading to head drops ``discovery_budget_ledger``."""
    with _fresh_database() as database_url:
        result = _run_alembic(database_url, "upgrade", "head")

        assert result.returncode == 0, result.stdout + result.stderr
        assert not _table_exists(database_url, "discovery_budget_ledger")


def test_the_downgrade_recreates_the_ledger_without_the_old_rows() -> None:
    """Negative path (N2 loop F): a row written before the drop is gone, and the downgrade restores an empty table."""
    with _fresh_database() as database_url:
        assert _run_alembic(database_url, "upgrade", PRE_DROP_REVISION).returncode == 0
        _insert_ledger_row(database_url)
        assert _run_alembic(database_url, "upgrade", "head").returncode == 0

        down = _run_alembic(database_url, "downgrade", PRE_DROP_REVISION)

        assert down.returncode == 0, down.stdout + down.stderr
        assert _table_exists(database_url, "discovery_budget_ledger")
        assert _ledger_row_count(database_url) == 0
