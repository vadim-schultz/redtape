"""The neuron price table and the cost formula (chapter E4, loop B)."""

from __future__ import annotations

import pytest
from discovery_ingest.extract.llm.prices import (
    UnknownModelError,
    cost,
    known_models,
)

LLAMA_8B = "@cf/meta/llama-3.1-8b-instruct"
LLAMA_70B = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


def test_cost_prices_the_reported_tokens() -> None:
    """cost · tokens in and out times the model's neurons per million, unrounded."""
    assert cost(LLAMA_8B, 1_000_000, 0) == 25_608
    assert cost(LLAMA_8B, 0, 1_000_000) == 75_147
    assert cost(LLAMA_70B, 2000, 500) == pytest.approx(2000 * 26_668 / 1e6 + 500 * 204_805 / 1e6)


def test_an_unknown_model_is_refused_rather_than_guessed() -> None:
    """cost · a model without a price row raises UnknownModelError naming it."""
    with pytest.raises(UnknownModelError, match="mystery-model"):
        cost("@cf/acme/mystery-model", 10, 10)


def test_the_table_lists_the_documented_models() -> None:
    """prices · the initial rows and the two candidate rows are present."""
    models = known_models()

    assert len(models) == 8
    assert LLAMA_8B in models and LLAMA_70B in models
    assert "@cf/openai/gpt-oss-20b" in models
