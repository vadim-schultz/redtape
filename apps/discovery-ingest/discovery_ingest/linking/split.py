"""Split an entry at the word ``oder``: each alternative is embedded and matched on its own (D2, step 4)."""

from __future__ import annotations

import re

SPLIT_PATTERN = re.compile(r"(?<!-)\s+oder\s+")
"""The word ``oder`` between spaces; a hyphen before the space keeps the word, as in "Bundes- oder Landesbehörden"."""


def split_alternatives(entry: str) -> list[str]:
    """Return the non-empty alternatives of ``entry``, in their order."""
    parts = (part.strip() for part in SPLIT_PATTERN.split(entry))
    return [part for part in parts if part]
