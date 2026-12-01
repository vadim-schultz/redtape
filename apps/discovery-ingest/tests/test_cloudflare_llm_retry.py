"""The Workers AI translator asks again when an answer is unusable, and fails the batch after three tries."""

from __future__ import annotations

import json

import pytest
from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.translation.adapters.cloudflare_llm import LlmTranslator
from discovery_ingest.translation.errors import UnusableOutputError
from discovery_ingest.translation.glossary import Glossary
from discovery_ingest.translation.units import TranslationBatch, TranslationUnit


class _EmptyFirstAnswers:
    """An llm client that answers an empty list for its first ``empty_calls`` calls, then answers the unit."""

    def __init__(self, empty_calls: int) -> None:
        self.calls = 0
        self._empty_calls = empty_calls

    def extract(self, messages: object, json_schema: object, *, max_tokens: int) -> LlmResult:
        """Return the model's JSON answer for the one unit of the batch."""
        self.calls += 1
        if self.calls <= self._empty_calls:
            parsed = json.dumps({"units": []})
        else:
            parsed = json.dumps({"units": [{"key": "card-1", "title": "Ticari faaliyet", "description": ""}]})
        return LlmResult(parsed, 10, 10, "fake-model", 1.0)


def _batch() -> TranslationBatch:
    """Return a batch of one card with a title and no description."""
    return TranslationBatch("de", "tr", (TranslationUnit("card-1", "Gewerbe anmelden", "", ""),), Glossary())


def test_an_empty_answer_is_asked_again_and_the_unit_comes_back() -> None:
    """Happy: the first answer is an empty list; the second answers the unit, and the batch is translated."""
    client = _EmptyFirstAnswers(empty_calls=1)
    outcome = LlmTranslator(client, model="fake-model", max_tokens=100).translate(_batch())
    assert client.calls == 2
    assert [result.key for result in outcome.results] == ["card-1"]


def test_an_answer_that_stays_empty_fails_the_batch_after_three_tries() -> None:
    """Negative: every answer is an empty list; the batch fails with UnusableOutputError after three calls."""
    client = _EmptyFirstAnswers(empty_calls=10)
    with pytest.raises(UnusableOutputError):
        LlmTranslator(client, model="fake-model", max_tokens=100).translate(_batch())
    assert client.calls == 3
