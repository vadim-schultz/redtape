"""Document summary: the rung of the summary ladder and the quality check of the representative text (S1)."""

from __future__ import annotations

import pytest
from app.features.documents.domain.summary import FragmentCheck, MemberExcerpt, SummaryRung, compose_summary

REPRESENTATIVE = "Der Personalausweis wird beim Bürgeramt beantragt. Die Gebühr beträgt 37 Euro."
LIST_TEXT = "- Passbild vorlegen.\n- Alten Ausweis mitbringen.\n- Gebühr bezahlen."
NO_SENTENCE_END = "Der Personalausweis wird beim Bürgeramt beantragt und die Gebühr beträgt 37 Euro"
FRAGMENT = "Wenn die Frist abläuft, ist der Antrag erneut zu stellen und die Gebühr fällt erneut an."
REQUIRED = 0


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
    summary = compose_summary(REPRESENTATIVE, [MemberExcerpt("Kurz.", REQUIRED)], is_fragment=_not_a_fragment)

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
    summary = compose_summary(weak, [MemberExcerpt("Kurz.", REQUIRED)], is_fragment=is_fragment)

    assert summary.rung is SummaryRung.NEEDS_SYNTHESIS
    assert summary.text == weak
