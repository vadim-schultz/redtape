"""Compose the summary of a document: keep the representative's text, or pick a member excerpt (D-4).

Rung 0 keeps the representative's description when it passes the quality check and the document has one distinct
source. A document with two or more distinct sources skips rung 0. Rung 1 takes the first usable member excerpt in role
order and trims it at a sentence end, or at a word break when there is none. When no text is usable, the summary
reports rung 2, and the representative's text stays until synthesis. Excerpts that overlap at 0.8 or more count as one
text. The fragment check is a parameter, so this module imports nothing from the resolution feature (I7).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Final, NamedTuple
from uuid import UUID

from app.features.discovery.domain.excerpt_bundle import BundledMention
from app.features.documents.domain.summary_overlap import distinct_by_text
from app.features.documents.domain.summary_text import FragmentCheck, passes_quality, usable

MULTI_SOURCE_COUNT: Final = 2


class SummaryRung(IntEnum):
    """The rung of the summary ladder that a summary came from."""

    REPRESENTATIVE = 0
    EXCERPT = 1
    NEEDS_SYNTHESIS = 2


@dataclass(frozen=True, slots=True)
class MemberExcerpt:
    """One mention text of a member, with the rank of its role, the source it came from and that source's title.

    A lower ``role_rank`` describes the document better. ``source`` is the procedure that the mention belongs to, and
    ``source_title`` is its German title, or ``None`` when the catalogue holds none.
    """

    text: str
    role_rank: int
    source: UUID
    source_title: str | None = None


class MemberMentionRef(NamedTuple):
    """One mention of a member before its text is read: the rank, source and source title, and its bundle slot."""

    role_rank: int
    source: UUID
    source_title: str | None
    bundled: BundledMention


@dataclass(frozen=True, slots=True)
class Summary:
    """The summary text and the rung it came from, with the procedure title of a rung 1 excerpt.

    At rung 2 the text is the representative's, until synthesis. ``source_title`` is set only at rung 1.
    """

    text: str | None
    rung: SummaryRung
    source_title: str | None = None


def compose_summary(
    representative: str | None,
    excerpts: Sequence[MemberExcerpt],
    *,
    is_fragment: FragmentCheck,
) -> Summary:
    """Return the summary of a document from its ``representative`` text and member ``excerpts``."""
    if passes_quality(representative, is_fragment) and _distinct_sources(excerpts) < MULTI_SOURCE_COUNT:
        return Summary(representative, SummaryRung.REPRESENTATIVE)
    excerpt = _best_excerpt(excerpts, is_fragment)
    if excerpt is None:
        return Summary(representative, SummaryRung.NEEDS_SYNTHESIS)
    return excerpt


def _best_excerpt(excerpts: Sequence[MemberExcerpt], is_fragment: FragmentCheck) -> Summary | None:
    """Return the rung 1 summary of the first usable excerpt in role order, or None when none is usable."""
    for excerpt in _in_role_order(excerpts):
        trimmed = usable(excerpt.text, is_fragment)
        if trimmed is not None:
            return Summary(trimmed, SummaryRung.EXCERPT, excerpt.source_title)
    return None


def _in_role_order(excerpts: Sequence[MemberExcerpt]) -> list[MemberExcerpt]:
    """Return ``excerpts`` with the best role first; excerpts of one role keep their input order."""
    return sorted(excerpts, key=lambda excerpt: excerpt.role_rank)


def _distinct_sources(excerpts: Sequence[MemberExcerpt]) -> int:
    """Return how many sources hold an excerpt that is not a near-duplicate of a better-ranked one."""
    kept = distinct_by_text(_in_role_order(excerpts), lambda excerpt: excerpt.text)
    return len({excerpt.source for excerpt in kept})
