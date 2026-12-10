"""Document summary: the rung of the summary ladder and the quality check of the representative text (S1)."""

from __future__ import annotations

import pytest
from app.features.documents.domain.summary import MemberExcerpt, SummaryRung, compose_summary

REPRESENTATIVE = "Der Personalausweis wird beim Bürgeramt beantragt. Die Gebühr beträgt 37 Euro."
REQUIRED = 0


def _not_a_fragment(_text: str) -> bool:
    """Return False: no text reads as a fragment in these tests."""
    return False


def test_good_representative_description_is_kept_as_rung_0() -> None:
    """A representative text that passes the quality check is the summary, and it comes from rung 0."""
    summary = compose_summary(REPRESENTATIVE, [MemberExcerpt("Kurz.", REQUIRED)], is_fragment=_not_a_fragment)

    assert summary.text == REPRESENTATIVE
    assert summary.rung is SummaryRung.REPRESENTATIVE


@pytest.mark.parametrize("weak", ["Ausweis.", None], ids=["short", "absent"])
def test_no_acceptable_excerpt_returns_rung_2_needed(weak: str | None) -> None:
    """A weak or absent representative with no passing excerpt gives rung 2, and the representative's text stays."""
    summary = compose_summary(weak, [MemberExcerpt("Kurz.", REQUIRED)], is_fragment=_not_a_fragment)

    assert summary.rung is SummaryRung.NEEDS_SYNTHESIS
    assert summary.text == weak
