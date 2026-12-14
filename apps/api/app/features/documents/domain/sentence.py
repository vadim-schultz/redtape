"""Sentence: the fragment rule for summary text, read as a sentence and not as a title (S1e)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SentenceWords:
    """The lowercase German word lists that the sentence rules read: finite verbs and subordinating openers."""

    finite_verbs: frozenset[str]
    clause_openers: frozenset[str]


def is_sentence_fragment(text: str, words: SentenceWords) -> bool:
    """Return whether ``text`` reads as a sentence fragment rather than a complete sentence."""
    raise NotImplementedError("S1e loop 1: the sentence fragment rule is not implemented yet")
