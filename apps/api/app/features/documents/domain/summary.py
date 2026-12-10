"""Compose the summary of a document: keep the representative's text, or report that it needs rung 2 (D-4).

Rung 0 keeps the representative's description when it passes the quality check. The fragment check is a parameter, so
this module imports nothing from the resolution feature (I7).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Final, TypeAlias

FragmentCheck: TypeAlias = Callable[[str], bool]
"""Return whether a text reads as a sentence fragment. The service passes the check in."""

MIN_SUMMARY_LENGTH: Final = 40
_SENTENCE_ENDINGS: Final = (".", "!", "?", "…")
_LIST_MARK: Final = re.compile(r"\s*(?:[-*•]|\d+[.)])\s")


class SummaryRung(IntEnum):
    """The rung of the summary ladder that a summary came from."""

    REPRESENTATIVE = 0
    EXCERPT = 1
    NEEDS_SYNTHESIS = 2


@dataclass(frozen=True, slots=True)
class MemberExcerpt:
    """One mention text of a member, with the rank of its role; a lower rank describes the document better."""

    text: str
    role_rank: int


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
    return Summary(representative, SummaryRung.NEEDS_SYNTHESIS)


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
