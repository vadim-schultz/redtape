"""Document summary: the rung of the summary ladder and the quality check of the representative text (S1)."""

from __future__ import annotations

from uuid import UUID

import pytest
from app.features.documents.domain.summary import (
    MemberExcerpt,
    Summary,
    SummaryRung,
    compose_summary,
)
from app.features.documents.domain.summary_text import FragmentCheck

REPRESENTATIVE = "Der Personalausweis wird beim Bürgeramt beantragt. Die Gebühr beträgt 37 Euro."
LIST_TEXT = "- Passbild vorlegen.\n- Alten Ausweis mitbringen.\n- Gebühr bezahlen."
NO_SENTENCE_END = "Der Personalausweis wird beim Bürgeramt beantragt und die Gebühr beträgt 37 Euro"
FRAGMENT = "Wenn die Frist abläuft, ist der Antrag erneut zu stellen und die Gebühr fällt erneut an."
REQUIRED = 0
FORM = 1
SOURCE_A = UUID("00000000-0000-0000-0000-00000000000a")
SOURCE_B = UUID("00000000-0000-0000-0000-00000000000b")
CARD_LIMIT = 300
FIRST_SENTENCE = "Der Antrag für den neuen Personalausweis wird beim Bürgeramt gestellt."
SENTENCE_THEN_WORDS = FIRST_SENTENCE + " " + "und dann werden die Unterlagen vollständig geprüft " * 6
WORDS_ONLY = "und dann werden die Unterlagen vollständig geprüft " * 8


def _not_a_fragment(_text: str) -> bool:
    """Return False: no text reads as a fragment in these tests."""
    return False


def _flags_only(flagged: str) -> FragmentCheck:
    """Return a fragment check that flags exactly ``flagged``."""

    def check(text: str) -> bool:
        """Return whether ``text`` is the flagged text."""
        return text == flagged

    return check


def test_good_representative_description_is_kept_as_rung_0() -> None:
    """A representative text that passes the quality check is the summary, and it comes from rung 0."""
    summary = compose_summary(REPRESENTATIVE, [MemberExcerpt("Kurz.", REQUIRED, SOURCE_A)], is_fragment=_not_a_fragment)

    assert summary.text == REPRESENTATIVE
    assert summary.rung is SummaryRung.REPRESENTATIVE


@pytest.mark.parametrize(
    ("weak", "is_fragment"),
    [
        pytest.param("Ausweis.", _not_a_fragment, id="short"),
        pytest.param(None, _not_a_fragment, id="absent"),
        pytest.param(LIST_TEXT, _not_a_fragment, id="list"),
        pytest.param(NO_SENTENCE_END, _not_a_fragment, id="no-sentence-end"),
        pytest.param(FRAGMENT, _flags_only(FRAGMENT), id="fragment"),
    ],
)
def test_no_acceptable_excerpt_returns_rung_2_needed(weak: str | None, is_fragment: FragmentCheck) -> None:
    """A representative that fails one quality rule, or is absent, with no passing excerpt gives rung 2."""
    summary = compose_summary(weak, [MemberExcerpt("Kurz.", REQUIRED, SOURCE_A)], is_fragment=is_fragment)

    assert summary.rung is SummaryRung.NEEDS_SYNTHESIS
    assert summary.text == weak


def _excerpt_summary(text: str) -> Summary:
    """Return the summary of a weak representative that has one member excerpt of ``text``."""
    return compose_summary("Ausweis.", [MemberExcerpt(text, REQUIRED, SOURCE_A)], is_fragment=_not_a_fragment)


def test_weak_description_is_replaced_by_a_better_member_excerpt() -> None:
    """A weak representative gives way to the excerpt of the best role that passes, read in role order, at rung 1."""
    excerpts = [
        MemberExcerpt("Der Antrag auf einen neuen Personalausweis wird beim Bürgeramt gestellt.", FORM, SOURCE_A),
        MemberExcerpt("Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis.", REQUIRED, SOURCE_A),
    ]
    summary = compose_summary("Ausweis.", excerpts, is_fragment=_not_a_fragment)

    assert summary.text == "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."
    assert summary.rung is SummaryRung.EXCERPT


def test_trim_never_cuts_inside_a_word() -> None:
    """A trimmed excerpt ends at a sentence end or before a space, within the card limit; no break means no excerpt."""
    sentence_cut = _excerpt_summary(SENTENCE_THEN_WORDS)
    word_cut = _excerpt_summary(WORDS_ONLY)
    unbroken = _excerpt_summary("X" * 400)

    assert sentence_cut.text == FIRST_SENTENCE
    assert word_cut.text is not None
    assert len(word_cut.text) <= CARD_LIMIT
    assert WORDS_ONLY.startswith(word_cut.text)
    assert WORDS_ONLY[len(word_cut.text)] == " "
    assert unbroken.rung is SummaryRung.NEEDS_SYNTHESIS


def test_two_distinct_sources_trigger_rung_1_even_when_rung_0_passes() -> None:
    """A passing representative with two distinct sources gives rung 1, with the best role excerpt across them."""
    excerpts = [
        MemberExcerpt("Der Antrag auf einen neuen Personalausweis wird beim Bürgeramt gestellt.", FORM, SOURCE_A),
        MemberExcerpt("Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis.", REQUIRED, SOURCE_B),
    ]
    summary = compose_summary(REPRESENTATIVE, excerpts, is_fragment=_not_a_fragment)

    assert summary.text == "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis."
    assert summary.rung is SummaryRung.EXCERPT


def test_one_source_with_a_passing_representative_keeps_rung_0() -> None:
    """Two mentions of one procedure are one source, so a passing representative stays at rung 0."""
    excerpts = [
        MemberExcerpt("Der Antrag auf einen neuen Personalausweis wird beim Bürgeramt gestellt.", FORM, SOURCE_A),
        MemberExcerpt("Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis.", REQUIRED, SOURCE_A),
    ]
    summary = compose_summary(REPRESENTATIVE, excerpts, is_fragment=_not_a_fragment)

    assert summary.text == REPRESENTATIVE
    assert summary.rung is SummaryRung.REPRESENTATIVE


def test_near_duplicate_excerpts_across_sources_count_as_one_source() -> None:
    """Near-duplicate excerpts of two procedures are one distinct text, so a passing representative stays at rung 0."""
    excerpts = [
        MemberExcerpt("Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis.", REQUIRED, SOURCE_A),
        MemberExcerpt(
            "Für den Personalausweis brauchen Sie ein Passbild und Ihren alten Ausweis bitte.", FORM, SOURCE_B
        ),
    ]
    summary = compose_summary(REPRESENTATIVE, excerpts, is_fragment=_not_a_fragment)

    assert summary.text == REPRESENTATIVE
    assert summary.rung is SummaryRung.REPRESENTATIVE


def test_two_sources_without_usable_excerpt_return_rung_2_needed() -> None:
    """A passing representative with two distinct sources and no usable excerpt gives rung 2, text unchanged."""
    excerpts = [
        MemberExcerpt("Kurz.", REQUIRED, SOURCE_A),
        MemberExcerpt("Ja.", FORM, SOURCE_B),
    ]
    summary = compose_summary(REPRESENTATIVE, excerpts, is_fragment=_not_a_fragment)

    assert summary.rung is SummaryRung.NEEDS_SYNTHESIS
    assert summary.text == REPRESENTATIVE
