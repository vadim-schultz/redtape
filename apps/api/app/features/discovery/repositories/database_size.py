"""Read the size of the current database from Postgres."""

from __future__ import annotations

from sqlalchemy import text

from app.db import engine


def read_database_size() -> int:
    """Return ``pg_database_size(current_database())`` in bytes."""
    with engine.connect() as connection:
        return int(connection.scalar(text("SELECT pg_database_size(current_database())")) or 0)
