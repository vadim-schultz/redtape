"""Bounded read cache for static payload bytes, keyed by storage key."""

from __future__ import annotations

from collections import OrderedDict
from typing import Final

DEFAULT_MAX_BYTES: Final = 8 * 1024 * 1024
"""Byte budget of one cache when the caller does not set one."""


class ReadCache:
    """Hold recently read object bytes up to ``max_bytes``; the least recently used entry goes first."""

    def __init__(self, *, max_bytes: int = DEFAULT_MAX_BYTES) -> None:
        """Start empty with a budget of ``max_bytes``."""
        self._max_bytes = max_bytes
        self._entries: OrderedDict[str, bytes] = OrderedDict()
        self._size = 0

    def get(self, key: str) -> bytes | None:
        """Return the cached bytes of ``key`` and mark them recently used, or ``None`` on a miss."""
        body = self._entries.get(key)
        if body is not None:
            self._entries.move_to_end(key)
        return body

    def put(self, key: str, body: bytes) -> None:
        """Cache ``body`` under ``key``; a body larger than the whole budget is not cached."""
        if len(body) > self._max_bytes:
            return
        self._forget(key)
        self._entries[key] = body
        self._size += len(body)
        self._evict()

    def _forget(self, key: str) -> None:
        """Drop the entry of ``key`` if one is cached."""
        old = self._entries.pop(key, None)
        if old is not None:
            self._size -= len(old)

    def _evict(self) -> None:
        """Drop least recently used entries until the cache fits its budget."""
        while self._size > self._max_bytes:
            _, body = self._entries.popitem(last=False)
            self._size -= len(body)
