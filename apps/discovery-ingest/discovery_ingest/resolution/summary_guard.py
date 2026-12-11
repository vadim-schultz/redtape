"""The guard of a summary: German, of a length the card can show, and no number or capitalised word its excerpts lack."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from discovery_ingest.resolution.summary_prompt import SUMMARY_MAX_CHARS

SUMMARY_MIN_CHARS: Final = 40
"""The shortest summary the guard accepts; a shorter text says too little to stand as a summary."""
_NUMBER: Final = re.compile(r"\d+")
_WORD: Final = re.compile(r"\w+")
_GERMAN_MARKERS: Final = frozenset(
    {
        "der",
        "die",
        "das",
        "und",
        "ist",
        "nicht",
        "mit",
        "für",
        "zu",
        "ein",
        "eine",
        "einen",
        "sie",
        "werden",
        "wird",
        "den",
        "dem",
        "des",
        "auf",
        "im",
        "bei",
        "von",
        "oder",
        "auch",
        "wenn",
        "sich",
        "sind",
        "kann",
    }
)
_ENGLISH_MARKERS: Final = frozenset(
    {
        "the",
        "and",
        "of",
        "is",
        "are",
        "with",
        "you",
        "your",
        "this",
        "that",
        "was",
        "were",
        "will",
        "can",
        "from",
        "by",
        "be",
        "it",
    }
)


def guard_summary(output: str, excerpts: Sequence[str]) -> str | None:
    """Return ``output`` stripped when it breaks no rule against ``excerpts``, or ``None`` when it breaks one."""
    text = output.strip()
    return None if _violations(text, excerpts) else text


def _violations(output: str, inputs: Sequence[str]) -> list[str]:
    """Return the names of the rules that ``output`` breaks against ``inputs``; an empty list means it passes."""
    rules = {
        "length": not SUMMARY_MIN_CHARS <= len(output) <= SUMMARY_MAX_CHARS,
        "language": not _is_german(output),
        "number": bool(_invented_numbers(output, inputs)),
        "proper_noun": bool(_invented_nouns(output, inputs)),
    }
    return [name for name, broken in rules.items() if broken]


def _is_german(text: str) -> bool:
    """Return whether ``text`` carries a German function word and no English one."""
    words = _lowered_words(text)
    return bool(words & _GERMAN_MARKERS) and not words & _ENGLISH_MARKERS


def _invented_numbers(output: str, inputs: Sequence[str]) -> set[str]:
    """Return the numbers of ``output`` that no input states."""
    return set(_NUMBER.findall(output)) - set(_NUMBER.findall(" ".join(inputs)))


def _invented_nouns(output: str, inputs: Sequence[str]) -> set[str]:
    """Return the capitalised words of ``output`` that no input contains, in any case."""
    known = _lowered_words(" ".join(inputs))
    return {word.lower() for word in _WORD.findall(output) if word[:1].isupper() and word.lower() not in known}


def _lowered_words(text: str) -> set[str]:
    """Return the lowercased word tokens of ``text``."""
    return {word.lower() for word in _WORD.findall(text)}
