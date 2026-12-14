"""Document sentence: the fragment rule for summary text reads a sentence, not a title (S1e)."""

from __future__ import annotations

import pytest
from app.features.documents.domain.sentence import SentenceWords, is_sentence_fragment

WORDS = SentenceWords(
    finite_verbs=frozenset({"ist", "wird", "steigt", "muss"}),
    clause_openers=frozenset({"wenn", "falls", "sofern", "sobald", "soweit", "weil", "obwohl"}),
)
MAIN_CLAUSE = "Die Frist wird verlängert und die Gebühr steigt erneut an."
OPENER_WITH_MAIN_CLAUSE = "Wenn die Frist abläuft, dann muss man die Gebühr erneut zahlen."
SUBORDINATE_CLAUSE = "Wenn die Frist abläuft."
SUBORDINATE_WITH_LISTED_VERB = "Wenn die Frist abgelaufen ist."
NOUN_PHRASE = "Antrag auf Verlängerung."


def test_complete_main_clause_is_not_a_fragment() -> None:
    """A complete main-clause sentence with a finite verb is not a fragment."""
    assert is_sentence_fragment(MAIN_CLAUSE, WORDS) is False


def test_subordinate_opener_with_a_main_clause_is_not_a_fragment() -> None:
    """A subordinate clause that a main clause follows is a complete sentence."""
    assert is_sentence_fragment(OPENER_WITH_MAIN_CLAUSE, WORDS) is False


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(SUBORDINATE_CLAUSE, id="subordinate-clause-alone"),
        pytest.param(SUBORDINATE_WITH_LISTED_VERB, id="subordinate-clause-with-listed-verb"),
        pytest.param(NOUN_PHRASE, id="noun-phrase-without-finite-verb"),
    ],
)
def test_subordinate_clause_alone_is_a_fragment(text: str) -> None:
    """A subordinate clause with no main clause, or a noun phrase with no finite verb, is a fragment."""
    assert is_sentence_fragment(text, WORDS) is True
