"""Run one candidate model over the gold pages and turn its summary into a selector input (K5)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx

from discovery_ingest.extract.llm.client import LlmClient
from discovery_ingest.extract.llm.cloudflare import CloudflareAiClient
from discovery_ingest.extract.llm.cloudflare_reasoning import CloudflareReasoningClient
from discovery_ingest.extract.llm.evaluation.cache import ResultCache
from discovery_ingest.extract.llm.evaluation.gold import GoldPage
from discovery_ingest.extract.llm.evaluation.runner import EvalRunner
from discovery_ingest.extract.llm.evaluation.setup import EvalSetup
from discovery_ingest.extract.llm.evaluation.summary import Summary, summarise
from discovery_ingest.extract.llm.model_choice import GoldResult
from discovery_ingest.extract.llm.prompt import PROMPT_VERSION
from discovery_ingest.extract.llm.taxonomy import Taxonomy
from discovery_ingest.llm_settings import LlmSettings

REASONING_MODELS: frozenset[str] = frozenset({"@cf/openai/gpt-oss-20b", "@cf/google/gemma-4-26b-a4b-it"})
"""The candidates whose catalog entry reports reasoning (read 2026-12-14); they answer through the chat endpoint."""

Family = Literal["standard", "reasoning"]


class ComparisonStopped(Exception):
    """A comparison run ended before its last page, so its summary would be partial."""


@dataclass(frozen=True, slots=True)
class ComparisonSetup:
    """What one comparison run measures: the model, the vocabulary, the call limits and the cache."""

    model: str
    taxonomy: Taxonomy
    settings: LlmSettings
    cache_dir: Path


def family_of(model: str) -> Family:
    """Return the adapter family of ``model``: reasoning for the listed models, standard for every other."""
    return "reasoning" if model in REASONING_MODELS else "standard"


def client_for(model: str, settings: LlmSettings, *, http: httpx.Client | None = None) -> LlmClient:
    """Return the adapter of ``model``'s family, built on ``settings``."""
    if family_of(model) == "reasoning":
        return CloudflareReasoningClient(settings, model=model, http=http)
    return CloudflareAiClient(settings, model=model, http=http)


def compare_on_gold(client: LlmClient, pages: Sequence[GoldPage], comparison: ComparisonSetup) -> Summary:
    """Run ``pages`` through ``client`` and return the pooled summary.

    A run that a provider refusal stops raises :class:`ComparisonStopped`, so a partial summary is never reported as a
    result.
    """
    run = EvalRunner(client, _setup(comparison), ResultCache(comparison.cache_dir)).run(pages)
    if run.stopped is not None:
        raise ComparisonStopped(
            f"the run stopped after {len(run.pages)} of {run.total_pages} pages: {run.stopped.message}"
        )
    return summarise(run.pages)


def _setup(comparison: ComparisonSetup) -> EvalSetup:
    settings = comparison.settings
    return EvalSetup(
        comparison.model,
        PROMPT_VERSION,
        comparison.taxonomy,
        settings.llm_max_tokens,
        settings.llm_input_chars,
    )


def gold_result(model: str, summary: Summary) -> GoldResult:
    """Return the selector input for ``model`` from its pooled ``summary``."""
    return GoldResult(
        model=model,
        grounded_rate=summary.grounded_rate,
        category_tag_agreement=summary.category_tag_agreement,
        document_precision=summary.documents.precision,
        document_recall=summary.documents.recall,
    )
