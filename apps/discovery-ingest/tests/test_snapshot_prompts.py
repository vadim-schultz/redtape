"""translate_page sends a page in prompts of at most 25 units and retries an unusable answer before the page fails."""

from __future__ import annotations

import pytest
from discovery_ingest.snapshot_translation import Block, SourcePage
from discovery_ingest.translation.errors import UnusableOutputError
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome, TranslationUnit, Usage
from discovery_ingest.worker.snapshot_translate import translate_page


class _PromptLog:
    """A translator that records the size of each prompt and answers empty on the calls it is told to fail."""

    def __init__(self, *, fail_calls: frozenset[int] = frozenset(), always_fail: bool = False) -> None:
        self.sizes: list[int] = []
        self._fail_calls = fail_calls
        self._always_fail = always_fail

    def translate(self, batch: TranslationBatch) -> TranslationOutcome:
        """Return a translation of each unit, or raise the empty-answer error the model gives."""
        index = len(self.sizes)
        self.sizes.append(len(batch.units))
        if self._always_fail or index in self._fail_calls:
            raise UnusableOutputError(f"the model answered 0 of {len(batch.units)} units")
        results = tuple(TranslationUnit(unit.key, f"t-{unit.key}", "") for unit in batch.units)
        return TranslationOutcome(results, Usage("neurons", float(len(batch.units))), "fake-model")


def _page(count: int) -> SourcePage:
    """Return a page of ``count`` paragraphs, one text each."""
    blocks = tuple(Block("p", (f"Absatz {number}.",)) for number in range(count))
    return SourcePage("https://www.example.de/seite", "0" * 64, False, blocks, ())


def test_a_long_page_is_sent_in_prompts_of_at_most_25_units() -> None:
    """Happy: 60 units go out as prompts of 25, 25 and 10, and the results keep the document order."""
    translator = _PromptLog()
    outcome = translate_page(translator, "tr", _page(60))
    assert translator.sizes == [25, 25, 10]
    assert [unit.key for unit in outcome.results] == [f"{number}.0" for number in range(60)]


def test_usage_and_model_add_up_over_the_prompts() -> None:
    """Guard: the neurons of every prompt are summed, and the model is the one that answered."""
    outcome = translate_page(_PromptLog(), "tr", _page(60))
    assert outcome.usage == Usage("neurons", 60.0)
    assert outcome.model == "fake-model"


def test_an_answer_with_no_units_is_retried_and_the_page_fails_after_three_prompts() -> None:
    """Negative: every prompt answers empty; the page fails with UnusableOutputError after three tries."""
    translator = _PromptLog(always_fail=True)
    with pytest.raises(UnusableOutputError):
        translate_page(translator, "tr", _page(5))
    assert translator.sizes == [5, 5, 5]


def test_an_empty_answer_on_one_try_is_retried_and_the_page_completes() -> None:
    """Happy: the first prompt answers empty once; the retry answers, and all five units come back."""
    translator = _PromptLog(fail_calls=frozenset({0}))
    outcome = translate_page(translator, "tr", _page(5))
    assert translator.sizes == [5, 5]
    assert len(outcome.results) == 5
