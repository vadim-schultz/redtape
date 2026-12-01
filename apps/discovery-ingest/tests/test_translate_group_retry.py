"""translate_call retries a card call whose answer is unusable, and fails the call after three tries."""

from __future__ import annotations

import pytest
from discovery_ingest.translation.errors import UnusableOutputError
from discovery_ingest.translation.glossary import Glossary
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome, TranslationUnit, Usage
from discovery_ingest.worker.translate_group import translate_call


class _EmptyFirstCalls:
    """A translator that answers empty for its first ``empty_calls`` calls, then answers every unit."""

    name = "fake"
    usage_unit = "neurons"
    repairs = False

    def __init__(self, empty_calls: int) -> None:
        self.calls = 0
        self._empty_calls = empty_calls

    def translate(self, batch: TranslationBatch) -> TranslationOutcome:
        """Return a translation of each unit, or raise the empty answer of the model."""
        self.calls += 1
        if self.calls <= self._empty_calls:
            raise UnusableOutputError("the model answered 0 of 1 units")
        results = tuple(TranslationUnit(unit.key, f"t-{unit.key}", "") for unit in batch.units)
        return TranslationOutcome(results, Usage("neurons", 1.0), "fake-model")


def _batch() -> TranslationBatch:
    """Return a batch of one card with a title and no description."""
    return TranslationBatch("de", "tr", (TranslationUnit("card-1", "Gewerbe anmelden", "", ""),), Glossary())


def test_an_empty_first_answer_is_retried_and_the_card_call_completes() -> None:
    """Happy: the first answer is empty; the retry answers, and the card comes back translated."""
    translator = _EmptyFirstCalls(empty_calls=1)
    result = translate_call(translator, _batch())
    assert translator.calls == 2
    assert len(result.checked) == 1
    assert result.checked[0].valid


def test_an_answer_that_stays_empty_fails_the_card_call_after_three_tries() -> None:
    """Negative: every answer is empty; the call fails with UnusableOutputError after three tries."""
    translator = _EmptyFirstCalls(empty_calls=10)
    with pytest.raises(UnusableOutputError):
        translate_call(translator, _batch())
    assert translator.calls == 3
