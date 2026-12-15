"""Fixtures for the PVOG backfill tests that write the backup table."""

from __future__ import annotations

import pytest
from scripts.pvog_category_backup import BACKUP_SCHEMA, BACKUP_TABLE
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema


@pytest.fixture
def backup_table(db_session: Session) -> None:
    """Create the backup schema and table, from the script module's definition, inside the test's transaction."""
    connection = db_session.connection()
    connection.execute(CreateSchema(BACKUP_SCHEMA, if_not_exists=True))
    BACKUP_TABLE.create(connection, checkfirst=True)
