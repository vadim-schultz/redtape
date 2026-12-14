"""The Workers AI adapter for reasoning models: the chat endpoint, the answer in ``message.content`` (K5)."""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.client import ChatMessage, LlmResult
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.json_types import JsonSchema
from discovery_ingest.llm_settings import LlmSettings

REASONING_TOKEN_LIMIT = 2048
"""The output limit of a reasoning call: the reasoning tokens count against it, so the answer needs the room."""


class CloudflareReasoningClient:
    """Call one reasoning model in JSON mode and read its answer from ``message.content``."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        model: str,
        http: httpx.Client | None = None,
        throttle: Throttle | StartPacer | None = None,
    ) -> None:
        """Keep the settings, the model, the HTTP client and the pacer (red stub: not wired yet)."""

    def extract(self, messages: Sequence[ChatMessage], json_schema: JsonSchema, *, max_tokens: int) -> LlmResult:
        """Return the answer in ``message.content`` (red stub: not written yet)."""
        raise NotImplementedError("K5 loop 2: the reasoning adapter is not written yet")
