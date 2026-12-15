"""The hash of a German source text: a translation unit's hash (stale when it differs) and an evidence text's key."""

from __future__ import annotations

import hashlib


def source_hash(title: str, description: str, *, recipe_version: str) -> str:
    """Return the SHA-256 hex digest of ``recipe_version``, ``title`` and ``description``, NUL-delimited.

    The delimiter keeps ``("ab", "c")`` and ``("a", "bc")`` apart; ``recipe_version`` is
    ``TRANSLATION_UNIT_RECIPE_VERSION``, so changing how the unit is built makes every translation stale.
    """
    return hashlib.sha256("\0".join((recipe_version, title, description)).encode()).hexdigest()


def evidence_key(text: str) -> str:
    """Return the SHA-256 hex digest of the exact German evidence ``text``, the key of its translations.

    The key is the text itself, so a changed text has a new key and a stored translation never goes stale.
    """
    return hashlib.sha256(text.encode()).hexdigest()
