"""Compose the summary of a document: keep the representative's text, or pick a member excerpt (D-4).

Rung 0 keeps the representative's description when it passes the quality check. Rung 1 takes the first usable member
excerpt in role order and trims it at a sentence end, or at a word break when there is none. When no text is usable,
the summary reports rung 2, and the representative's text stays until synthesis. The fragment check is a parameter,
so this module imports nothing from the resolution feature (I7).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Final, TypeAlias
from uuid import UUID

FragmentCheck: TypeAlias = Callable[[str], bool]
"""Return whether a text reads as a sentence fragment. The service passes the check in."""

MIN_SUMMARY_LENGTH: Final = 40
SUMMARY_MAX_LENGTH: Final = 300
_SENTENCE_ENDINGS: Final = (".", "!", "?", "…")
_SENTENCE_END: Final = re.compile(r"[.!?…](?=\s|$)")
_LIST_MARK: Final = re.compile(r"\s*(?:[-*•]|\d+[.)])\s")
_WORD_BREAK: Final = re.compile(r"\s+\S*$")


class SummaryRung(IntEnum):
    """The rung of the summary ladder that a summary came from."""

    REPRESENTATIVE = 0
    EXCERPT = 1
    NEEDS_SYNTHESIS = 2


@dataclass(frozen=True, slots=True)
class MemberExcerpt:
    """One mention text of a member, with the rank of its role and the source it came from.

    A lower ``role_rank`` describes the document better. ``source`` is the procedure that the mention belongs to.
    """

    text: str
    role_rank: int
    source: UUID


@dataclass(frozen=True, slots=True)
class Summary:
    """The summary text and the rung it came from. At rung 2 the text is the representative's, until synthesis."""

    text: str | None
    rung: SummaryRung


def compose_summary(
    representative: str | None,
    excerpts: Sequence[MemberExcerpt],
    *,
    is_fragment: FragmentCheck,
) -> Summary:
    """Return the summary of a document from its ``representative`` text and member ``excerpts``."""
    if _passes_quality(representative, is_fragment):
        return Summary(representative, SummaryRung.REPRESENTATIVE)
    excerpt = _best_excerpt(excerpts, is_fragment)
    if excerpt is None:
        return Summary(representative, SummaryRung.NEEDS_SYNTHESIS)
    return Summary(excerpt, SummaryRung.EXCERPT)


def _passes_quality(text: str | None, is_fragment: FragmentCheck) -> bool:
    """Return whether ``text`` is a full sentence text: long enough, ending at a sentence end, no list, no fragment."""
    if text is None:
        return False
    return text.rstrip().endswith(_SENTENCE_ENDINGS) and _is_clean(text, is_fragment)


def _is_clean(text: str, is_fragment: FragmentCheck) -> bool:
    """Return whether ``text`` is long enough, has no list and is not a fragment."""
    return len(text.strip()) >= MIN_SUMMARY_LENGTH and not _has_list(text) and not is_fragment(text)


def _has_list(text: str) -> bool:
    """Return whether a line of ``text`` opens with a bullet or a number."""
    return any(_LIST_MARK.match(line) for line in text.splitlines())


def _best_excerpt(excerpts: Sequence[MemberExcerpt], is_fragment: FragmentCheck) -> str | None:
    """Return the trimmed text of the first usable excerpt in role order, or None when none is usable."""
    ordered = sorted(excerpts, key=lambda excerpt: excerpt.role_rank)
    usable = (_usable(excerpt.text, is_fragment) for excerpt in ordered)
    return next((text for text in usable if text is not None), None)


def _usable(text: str, is_fragment: FragmentCheck) -> str | None:
    """Return ``text`` trimmed to the limit when the trimmed text is clean, else None."""
    trimmed = _trim(text)
    if trimmed is None or not _is_clean(trimmed, is_fragment):
        return None
    return trimmed


def _trim(text: str) -> str | None:
    """Return ``text`` within the limit, cut at its last sentence end or else its last word break; None if neither."""
    stripped = text.strip()
    if len(stripped) <= SUMMARY_MAX_LENGTH:
        return stripped
    return _sentence_prefix(stripped) or _word_prefix(stripped[:SUMMARY_MAX_LENGTH])


def _sentence_prefix(text: str) -> str | None:
    """Return the text up to its last sentence end within the limit, or None when there is none."""
    ends = [match.end() for match in _SENTENCE_END.finditer(text) if match.end() <= SUMMARY_MAX_LENGTH]
    return text[: ends[-1]] if ends else None


def _word_prefix(window: str) -> str | None:
    """Return the window up to its last word break, or None when the window holds no break."""
    match = _WORD_BREAK.search(window)
    return None if match is None else window[: match.start()]
