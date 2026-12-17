"""Content addressing: the SHA-256 of a payload's bytes and the key that names the object."""

from __future__ import annotations

import hashlib
from typing import Final

KEY_VERSION: Final = "v1"
"""Layout version segment of every static content key."""


def content_sha256(body: bytes) -> str:
    """Return the lowercase hex SHA-256 digest of ``body``."""
    return hashlib.sha256(body).hexdigest()


def static_key(kind: str, entity: str, digest: str) -> str:
    """Return the content-addressed key ``{kind}/v1/{entity}/{digest}.json`` for one payload."""
    return f"{kind}/{KEY_VERSION}/{entity}/{digest}.json"
