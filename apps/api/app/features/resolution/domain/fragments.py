"""Fragments: the pure classifier that tells a document name from a sentence fragment.

A title is a fragment when one rule in :data:`FRAGMENT_RULES` flags it. Each rule reads the words of the title and says
whether they look like a clause. The rules run in tuple order, and each one is a named function, so one rule can be
tuned at a time without touching the others. The word lists the rules read live in ``fragment_words``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final, TypeAlias

from app.features.resolution.domain.fragment_words import CLAUSE_OPENERS, DOCUMENT_NOUN_STEMS, FINITE_VERBS

Words: TypeAlias = tuple[str, ...]
FragmentRule: TypeAlias = Callable[[Words], bool]

_WORD: Final = re.compile(r"[^\W\d_]+")


def is_document_name(title: str) -> bool:
    """Return whether ``title`` names a document type. A title with no word, or one that a rule flags, does not."""
    words = _words(title)
    return bool(words) and not any(rule(words) for rule in FRAGMENT_RULES)


def opens_with_clause_word(words: Words) -> bool:
    """Return whether the first word is a conditional or causal word and the title names no document noun."""
    return words[0].lower() in CLAUSE_OPENERS and not _has_document_noun(words)


def starts_lowercase_without_document_noun(words: Words) -> bool:
    """Return whether the title starts with a lowercase letter and names no document noun, as German nouns do."""
    return words[0][0].islower() and not _has_document_noun(words)


def finite_verb_without_document_noun(words: Words) -> bool:
    """Return whether the title carries a finite verb and names no document noun."""
    return any(word.lower() in FINITE_VERBS for word in words) and not _has_document_noun(words)


FRAGMENT_RULES: Final[tuple[FragmentRule, ...]] = (
    opens_with_clause_word,
    starts_lowercase_without_document_noun,
    finite_verb_without_document_noun,
)
"""The fragment rules in the order they are tried. A title that one of them flags is a fragment.

Each rule expects the non-empty words of one title. :func:`is_document_name` checks that before it calls a rule.
"""


def _words(title: str) -> Words:
    """Return the runs of letters in ``title``, in order."""
    return tuple(_WORD.findall(title))


def _has_document_noun(words: Words) -> bool:
    """Return whether one of ``words`` contains a document-noun stem."""
    return any(stem in word.lower() for word in words for stem in DOCUMENT_NOUN_STEMS)
