"""The backup migration's downgrade: it drops an empty backup table, and it refuses while the table holds rows."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from pvog_backfill_support import CROSSWALK, backup_rows, planted_mention
from scripts.backfill_pvog_category_codes import run_backfill
from sqlalchemy import Connection
from sqlalchemy.orm import Session

pytestmark = pytest.mark.usefixtures("backup_table")

MIGRATION = Path(__file__).resolve().parents[2] / "alembic" / "versions" / "20261211_pvog_category_backup.py"


def _downgrade(connection: Connection) -> None:
    """Run the migration's downgrade on ``connection``, so the change stays in the test's transaction."""
    spec = importlib.util.spec_from_file_location("pvog_category_backup_migration", MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with Operations.context(MigrationContext.configure(connection)):
        module.downgrade()


def _has_backup_table(connection: Connection) -> bool:
    """Return whether the backup table exists in its schema."""
    return sa.inspect(connection).has_table("pvog_category_backfill_backup", schema="pvog_backfill")


def test_downgrade_drops_an_empty_backup_table(db_session: Session) -> None:
    """Happy path: with no backup rows, the downgrade drops the backup table and its schema."""
    _downgrade(db_session.connection())

    assert not _has_backup_table(db_session.connection())


def test_downgrade_refuses_while_the_backup_holds_rows(db_session: Session) -> None:
    """Negative path: with backup rows present, the downgrade raises and keeps the table and its rows."""
    mapped = planted_mention(db_session)
    run_backfill(db_session, apply=True, crosswalk=CROSSWALK)

    with pytest.raises(sa.exc.DBAPIError, match="backup"), db_session.begin_nested():
        _downgrade(db_session.connection())

    assert _has_backup_table(db_session.connection())
    assert len(backup_rows(db_session, [mapped.id])) == 1
