"""The Workers AI adapter: the only module that knows the bearer token, the endpoint paths and the envelope."""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.client import ChatMessage, LlmResult
from discovery_ingest.extract.llm.envelope import read_result
from discovery_ingest.extract.llm.payloads import run_body
from discovery_ingest.extract.llm.schema_prep import prepare_schema
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.extract.llm.transport import DEFAULT_MIN_INTERVAL_SECONDS as DEFAULT_MIN_INTERVAL_SECONDS
from discovery_ingest.extract.llm.transport import CloudflareTransport
from discovery_ingest.json_types import JsonSchema
from discovery_ingest.llm_settings import LlmSettings


class CloudflareAiClient:
    """Call one Workers AI model in JSON mode; every request enters the pacer, so starts stay spaced under concurrency."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        model: str | None = None,
        http: httpx.Client | None = None,
        throttle: Throttle | StartPacer | None = None,
    ) -> None:
        """Wire the credentials and the model (missing ones raise :class:`ValueError`), the pacer and HTTP."""
        self._transport = CloudflareTransport(settings, http=http, throttle=throttle)
        chosen = model or settings.llm_model
        if not chosen:
            raise ValueError("no model: pass one or set LLM_MODEL")
        self._model = chosen

    def extract(self, messages: Sequence[ChatMessage], json_schema: JsonSchema, *, max_tokens: int) -> LlmResult:
        """Return the model's JSON answer and usage, or raise the :class:`LlmError` the response stands for."""
        body = run_body(messages, prepare_schema(json_schema), max_tokens)
        return read_result(self._transport.post("run", body, model=self._model), self._model)
