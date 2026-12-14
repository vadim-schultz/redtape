"""Sentence: the fragment rule for summary text, read as a sentence and not as a title (S1e).

A text is a fragment when it has no word, or when one rule in :data:`SENTENCE_RULES` flags it. The rules read the
clauses of the text, split at commas, and the word lists that the provider passes in, so this module imports nothing
from the resolution feature (I7). A finite verb is required in a sentence. Its presence is never a fragment signal, as
it is in the title rule.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, TypeAlias

_WORD: Final = re.compile(r"[^\W\d_]+")


@dataclass(frozen=True, slots=True)
class SentenceWords:
    """The lowercase German word lists that the sentence rules read: finite verbs and subordinating openers."""

    finite_verbs: frozenset[str]
    clause_openers: frozenset[str]


SUMMARY_FINITE_VERBS: Final = frozenset(
    {
        "ist",
        "sind",
        "bin",
        "bist",
        "seid",
        "war",
        "waren",
        "wäre",
        "wären",
        "wird",
        "werden",
        "wurde",
        "wurden",
        "hat",
        "haben",
        "habe",
        "hatte",
        "hatten",
        "kann",
        "können",
        "muss",
        "müssen",
        "soll",
        "sollen",
        "sollte",
        "sollten",
        "darf",
        "dürfen",
        "gilt",
        "gelten",
        "gibt",
        "liegt",
        "liegen",
        "lag",
        # S1e additions: finite forms that complete summary sentences carry.
        "brauchen",
        "braucht",
        "brauchst",
        "brauche",
        "beträgt",
        "läuft",
        "endet",
        "steigt",
        "erhält",
        "benötigt",
        "prüft",
        "stellt",
        "zahlt",
        "bleibt",
        "reicht",
        "bringen",
    }
)
"""The finite verb forms of summary sentences, in lowercase. The documents domain owns this list; the resolution
list in ``fragment_words`` and the title rule stay as they are."""


Words: TypeAlias = tuple[str, ...]
Clauses: TypeAlias = tuple[Words, ...]
SentenceRule: TypeAlias = Callable[[Clauses, SentenceWords], bool]


def is_sentence_fragment(text: str, words: SentenceWords) -> bool:
    """Return whether ``text`` is a fragment: it has no word, or one rule in ``SENTENCE_RULES`` flags it."""
    clauses = _clauses(text)
    return not clauses or any(rule(clauses, words) for rule in SENTENCE_RULES)


def has_no_finite_verb(clauses: Clauses, words: SentenceWords) -> bool:
    """Return whether no clause of the text carries a finite verb."""
    return not _any_finite_verb(clauses, words)


def opens_without_main_clause(clauses: Clauses, words: SentenceWords) -> bool:
    """Return whether the first clause opens with a subordinating word and no later clause has a finite verb."""
    opens_subordinate = clauses[0][0].lower() in words.clause_openers
    return opens_subordinate and not _any_finite_verb(clauses[1:], words)


SENTENCE_RULES: Final[tuple[SentenceRule, ...]] = (
    has_no_finite_verb,
    opens_without_main_clause,
)
"""The fragment rules in the order they are tried. A text that one of them flags is a fragment.

Each rule expects the non-empty clauses of one text. :func:`is_sentence_fragment` checks that before it calls a rule.
"""


def _clauses(text: str) -> Clauses:
    """Return the words of each comma-separated clause of ``text``, leaving out clauses with no word."""
    parts = (tuple(_WORD.findall(part)) for part in text.split(","))
    return tuple(part for part in parts if part)


def _any_finite_verb(clauses: Clauses, words: SentenceWords) -> bool:
    """Return whether one word of one clause in ``clauses`` is a finite verb."""
    return any(word.lower() in words.finite_verbs for clause in clauses for word in clause)
