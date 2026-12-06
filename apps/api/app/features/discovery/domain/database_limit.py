"""Database size headroom: the cached size compared with the soft limit, with no HTTP or session code."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)

SOFT_LIMIT_DETAIL = "database_soft_limit"
"""The 507 detail workers recognise: they stop with ``db_limit`` instead of failing the task."""
CACHE_SECONDS = 300.0


class DatabaseSoftLimitError(Exception):
    """The database is larger than ``db_soft_limit_bytes``."""


@dataclass(slots=True)
class _CachedSize:
    bytes: int
    read_at: float


class HeadroomCheck:
    """Compare the database size, cached for five minutes, with the soft limit; the caller injects the read and the limit."""

    def __init__(
        self,
        *,
        read_size: Callable[[], int],
        limit: Callable[[], int],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Inject the size query, the ``limit`` lookup and a monotonic ``clock``."""
        self._read_size = read_size
        self._clock = clock
        self.limit = limit
        self._cached: _CachedSize | None = None

    def ensure_room(self) -> None:
        """Raise :class:`DatabaseSoftLimitError` above the limit; fail open when the size cannot be read."""
        size = self._size()
        if size is not None and size > self.limit():
            raise DatabaseSoftLimitError(SOFT_LIMIT_DETAIL)

    def _size(self) -> int | None:
        now = self._clock()
        if self._cached is not None and now - self._cached.read_at < CACHE_SECONDS:
            return self._cached.bytes
        return self._measure(now)

    def _measure(self, now: float) -> int | None:
        try:
            size = self._read_size()
        except SQLAlchemyError:
            logger.warning("could not read the database size; letting the write through", exc_info=True)
            return None
        self._cached = _CachedSize(size, now)
        return size
