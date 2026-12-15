"""The translation engine's default model: the production translation model, unless a model is set (chapter O9)."""

from __future__ import annotations

import httpx
import pytest
from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.translation.adapters import cloudflare_llm
from discovery_ingest.translation.registry import EngineConfig, build_engine
from discovery_ingest.translation.settings import load_translation_settings

PRODUCTION_TRANSLATION_MODEL = "@cf/mistralai/mistral-small-3.1-24b-instruct"
EXPLICIT_LLM_MODEL = "@cf/meta/llama-3.1-8b-instruct"
ENV_NAMES = ("TRANSLATION_MODEL", "LLM_MODEL", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_API_TOKEN")


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def built_models(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Return the list that collects the model of each Workers AI client the llm engine builds."""
    models: list[str] = []

    class _RecordingClient:
        """Stand-in for the Workers AI client: it records the model it was built with and does nothing else."""

        def __init__(self, settings: LlmSettings, *, model: str, http: httpx.Client | None, throttle: Throttle) -> None:
            """Record ``model``; the other arguments are accepted and unused."""
            models.append(model)

    monkeypatch.setattr(cloudflare_llm, "CloudflareAiClient", _RecordingClient)
    return models


def test_translation_model_defaults_to_the_production_translation_model(built_models: list[str]) -> None:
    """translate · with TRANSLATION_MODEL and LLM_MODEL both unset, the llm engine builds the production translation model."""
    build_engine("llm", EngineConfig(model=load_translation_settings().translation_model))

    assert built_models == [PRODUCTION_TRANSLATION_MODEL]


def test_an_explicit_llm_model_wins_over_the_translation_default(
    monkeypatch: pytest.MonkeyPatch, built_models: list[str]
) -> None:
    """translate · an LLM_MODEL set in the environment, with no TRANSLATION_MODEL, is the model the llm engine builds."""
    monkeypatch.setenv("LLM_MODEL", EXPLICIT_LLM_MODEL)

    build_engine("llm", EngineConfig(model=load_translation_settings().translation_model))

    assert built_models == [EXPLICIT_LLM_MODEL]
