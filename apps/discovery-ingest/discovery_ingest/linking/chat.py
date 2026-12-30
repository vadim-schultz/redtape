"""The chat call of the linker: one request to the chat endpoint, with three tries for a retryable failure (D2, step 5)."""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx
from pydantic import JsonValue

from discovery_ingest.extract.llm.classify import json_payload
from discovery_ingest.extract.llm.errors import LlmInvalidOutput, LlmRequestError
from discovery_ingest.extract.llm.payloads import Body
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.extract.llm.transport import CloudflareTransport
from discovery_ingest.linking.settings import LinkSettings

TRIES = 3
"""Attempts of a retryable failure before the run stops (the rule of D2, Errors)."""
PAUSE_SECONDS = 3.0
"""The pause after the first failed try; each further pause is one step longer."""


class CloudflareChat:
    """Ask one chat model and return the text of its answer; a failed request raises its typed error."""

    def __init__(
        self,
        settings: LinkSettings,
        *,
        http: httpx.Client | None = None,
        throttle: StartPacer | None = None,
        pause: Callable[[float], None] = time.sleep,
    ) -> None:
        """Wire the transport from ``settings``; ``pause`` is the wait between tries, injected by the tests."""
        self._transport = CloudflareTransport(settings, http=http, throttle=throttle)
        self._pause = pause

    def answer(self, model: str, system: str, user: str, *, max_tokens: int) -> str:
        """Return the message content of the answer, or raise the error of the last try."""
        body = _chat_body(model, system, user, max_tokens)
        return self._with_tries(lambda: _content(self._transport.post("chat", body)))

    def _with_tries(self, call: Callable[[], str]) -> str:
        for attempt in range(1, TRIES):
            try:
                return call()
            except LlmRequestError as err:
                self._pause_before_retry(err, attempt)
        return call()

    def _pause_before_retry(self, err: LlmRequestError, attempt: int) -> None:
        """Raise ``err`` unless it is retryable; a retryable failure waits one step longer after each try."""
        if not err.retryable:
            raise err
        self._pause(PAUSE_SECONDS * attempt)


def _chat_body(model: str, system: str, user: str, max_tokens: int) -> Body:
    """Return the chat body of the probe: temperature 0, no response format, the two messages."""
    return {
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }


def _content(response: httpx.Response) -> str:
    """Return ``message.content`` of the first choice, or ``""`` when the model wrote none."""
    message = _first_choice(response).get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, str) else ""


def _first_choice(response: httpx.Response) -> dict[str, JsonValue]:
    """Return the first choice of a chat answer; raise :class:`LlmInvalidOutput` when the answer has none."""
    payload = json_payload(response)
    if payload is None:
        raise LlmInvalidOutput("the chat answer has no JSON body")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise LlmInvalidOutput("the chat answer has no choices")
    return choices[0]
