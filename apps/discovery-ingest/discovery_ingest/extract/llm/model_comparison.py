"""Run one candidate model over the gold pages and turn its summary into a selector input (K5)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import httpx

from discovery_ingest.extract.llm.client import LlmClient
from discovery_ingest.extract.llm.evaluation.gold import GoldPage
from discovery_ingest.extract.llm.evaluation.summary import Summary
from discovery_ingest.extract.llm.model_choice import GoldResult
from discovery_ingest.extract.llm.taxonomy import Taxonomy
from discovery_ingest.llm_settings import LlmSettings

Family = Literal["standard", "reasoning"]


def family_of(model: str) -> Family:
    """Return the adapter family of ``model`` (red stub: not written yet)."""
    raise NotImplementedError("K5 loop 3: the family table is not written yet")


def client_for(model: str, settings: LlmSettings, *, http: httpx.Client | None = None) -> LlmClient:
    """Return the adapter for ``model``'s family (red stub: not written yet)."""
    raise NotImplementedError("K5 loop 3: the adapter factory is not written yet")


def compare_on_gold(
    model: str,
    client: LlmClient,
    pages: Sequence[GoldPage],
    taxonomy: Taxonomy,
    *,
    settings: LlmSettings,
    cache_dir: Path,
    neuron_budget: float,
) -> Summary:
    """Run ``pages`` through ``client`` and return the pooled summary (red stub: not written yet)."""
    raise NotImplementedError("K5 loop 3: the comparison run is not written yet")


def gold_result(model: str, summary: Summary) -> GoldResult:
    """Return the selector input for ``model`` from its pooled ``summary`` (red stub: not written yet)."""
    raise NotImplementedError("K5 loop 3: the selector input is not written yet")
