"""Token overlap of summary texts: texts that share most of their words count as one text (D-4)."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Final, TypeVar

NEAR_DUPLICATE_OVERLAP: Final = 0.8
_TOKEN: Final = re.compile(r"\w+")
_Item = TypeVar("_Item")


def distinct_by_text(items: Sequence[_Item], text_of: Callable[[_Item], str]) -> list[_Item]:
    """Return the items whose text does not near-duplicate the text of an earlier item, in input order."""
    kept: list[_Item] = []
    for item in items:
        if not any(_near_duplicate(text_of(item), text_of(earlier)) for earlier in kept):
            kept.append(item)
    return kept


def _near_duplicate(first: str, second: str) -> bool:
    """Return whether the word tokens of two texts overlap at ``NEAR_DUPLICATE_OVERLAP`` or more (Jaccard)."""
    left, right = _tokens(first), _tokens(second)
    return len(left & right) >= NEAR_DUPLICATE_OVERLAP * len(left | right)


def _tokens(text: str) -> frozenset[str]:
    """Return the lowercased word tokens of ``text``."""
    return frozenset(token.lower() for token in _TOKEN.findall(text))
