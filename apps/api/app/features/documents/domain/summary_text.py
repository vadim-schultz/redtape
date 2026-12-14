"""Text checks of a summary: the length limit, the cut at a sentence end or a word break, and the quality gate (D-4)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final, TypeAlias

FragmentCheck: TypeAlias = Callable[[str], bool]
"""Return whether a text reads as a sentence fragment. The service passes the check in."""

MIN_SUMMARY_LENGTH: Final = 40
SUMMARY_MAX_LENGTH: Final = 300
_SENTENCE_ENDINGS: Final = (".", "!", "?", "…")
_SENTENCE_END: Final = re.compile(r"[.!?…](?=\s|$)")
_LIST_MARK: Final = re.compile(r"\s*(?:[-*•]|\d+[.)])\s")
_WORD_BREAK: Final = re.compile(r"\s+\S*$")


def passes_quality(text: str | None, is_fragment: FragmentCheck) -> bool:
    """Return whether ``text`` is a full sentence text: clean, and ending at a sentence end."""
    if text is None:
        return False
    return text.rstrip().endswith(_SENTENCE_ENDINGS) and is_clean(text, is_fragment)


def is_clean(text: str, is_fragment: FragmentCheck) -> bool:
    """Return whether ``text`` is long enough, has no list and is not a fragment."""
    return len(text.strip()) >= MIN_SUMMARY_LENGTH and not _has_list(text) and not is_fragment(text)


def usable(text: str, is_fragment: FragmentCheck) -> str | None:
    """Return ``text`` trimmed to the limit when the trimmed text is clean, else None."""
    trimmed = trim(text)
    if trimmed is None or not is_clean(trimmed, is_fragment):
        return None
    return trimmed


def trim(text: str) -> str | None:
    """Return ``text`` within the limit, cut at its last sentence end or else its last word break; None if neither."""
    stripped = text.strip()
    if len(stripped) <= SUMMARY_MAX_LENGTH:
        return stripped
    return _sentence_prefix(stripped) or _word_prefix(stripped[:SUMMARY_MAX_LENGTH])


def _has_list(text: str) -> bool:
    """Return whether a line of ``text`` opens with a bullet or a number."""
    return any(_LIST_MARK.match(line) for line in text.splitlines())


def _sentence_prefix(text: str) -> str | None:
    """Return the text up to its last sentence end within the limit, or None when there is none."""
    ends = [match.end() for match in _SENTENCE_END.finditer(text) if match.end() <= SUMMARY_MAX_LENGTH]
    return text[: ends[-1]] if ends else None


def _word_prefix(window: str) -> str | None:
    """Return the window up to its last word break, or None when the window holds no break."""
    match = _WORD_BREAK.search(window)
    return None if match is None else window[: match.start()]
