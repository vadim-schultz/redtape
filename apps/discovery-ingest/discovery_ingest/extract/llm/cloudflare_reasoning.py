"""The Workers AI adapter for reasoning models: the chat endpoint, the answer in ``message.content`` (K5)."""

from __future__ import annotations

from collections.abc import Sequence

import httpx
from pydantic import JsonValue

from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.classify import json_payload
from discovery_ingest.extract.llm.client import ChatMessage, LlmResult
from discovery_ingest.extract.llm.envelope import reported_neurons, require_json, token_count
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.payloads import chat_body
from discovery_ingest.extract.llm.schema_prep import prepare_schema
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.extract.llm.transport import CloudflareTransport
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
        """Wire the credentials (missing ones raise :class:`ValueError`), the model, the pacer and HTTP."""
        self._transport = CloudflareTransport(settings, http=http, throttle=throttle)
        self._model = model

    def extract(self, messages: Sequence[ChatMessage], json_schema: JsonSchema, *, max_tokens: int) -> LlmResult:
        """Return the answer in ``message.content`` and its usage; the reasoning family always runs at 2,048 tokens."""
        body = chat_body(self._model, messages, prepare_schema(json_schema), REASONING_TOKEN_LIMIT)
        return _read_answer(self._transport.post("chat", body), self._model)


def _read_answer(response: httpx.Response, model: str) -> LlmResult:
    """Return the :class:`LlmResult` of a 2xx chat response, or raise :class:`LlmInvalidOutput`."""
    payload = json_payload(response)
    if payload is None:
        raise LlmInvalidOutput("Cloudflare answered 200 without a JSON body")
    content = _message_content(payload)
    require_json(content)
    fields = _usage_fields(payload)
    return LlmResult(
        content,
        token_count(fields.get("prompt_tokens")),
        token_count(fields.get("completion_tokens")),
        model,
        reported_neurons(fields.get("neurons")),
    )


def _usage_fields(payload: dict[str, JsonValue]) -> dict[str, JsonValue]:
    usage = payload.get("usage")
    return usage if isinstance(usage, dict) else {}


def _message_content(payload: dict[str, JsonValue]) -> str:
    """Return ``message.content`` of the first choice; raise when the answer was cut at the token limit or is missing."""
    choice = _first_choice(payload)
    if choice.get("finish_reason") == "length":
        raise LlmInvalidOutput("the reasoning answer reached the token limit before the answer was written")
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise LlmInvalidOutput("the model answer is missing from message.content")
    return content


def _first_choice(payload: dict[str, JsonValue]) -> dict[str, JsonValue]:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise LlmInvalidOutput("Cloudflare answered 200 without choices")
    return choices[0]
