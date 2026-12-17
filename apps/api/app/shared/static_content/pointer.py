"""The pointer to one stored static payload: its key, the SHA-256 of its bytes and their size."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StaticContentPointer:
    """Where one static payload lives, as a pointer row records it: key, content hash and size in bytes."""

    storage_key: str
    content_sha256: str
    size_bytes: int
