"""Wire the database size read into the soft-limit headroom check that the machine write routes consult."""

from __future__ import annotations

import time
from collections.abc import Callable

from app.config import settings
from app.features.discovery.domain.database_limit import SOFT_LIMIT_DETAIL, DatabaseSoftLimitError, HeadroomCheck
from app.features.discovery.repositories.database_size import read_database_size

__all__ = [
    "SOFT_LIMIT_DETAIL",
    "DatabaseHeadroom",
    "DatabaseSoftLimitError",
    "configured_limit",
    "db_headroom",
]


def configured_limit() -> int:
    """Return the soft limit currently configured."""
    return settings.db_soft_limit_bytes


class DatabaseHeadroom(HeadroomCheck):
    """The headroom check bound to the Postgres size read and the configured soft limit."""

    def __init__(
        self,
        *,
        read_size: Callable[[], int] = read_database_size,
        limit: Callable[[], int] = configured_limit,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Bind the production size read and limit unless a caller injects its own."""
        super().__init__(read_size=read_size, limit=limit, clock=clock)


db_headroom = DatabaseHeadroom()
"""The headroom check that the route guards and the backfill scripts share."""
