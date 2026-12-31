"""The naming model: one chat call per batch over the Workers AI transport, answered as text (D1, step 8)."""

from __future__ import annotations

import httpx

from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.classify import json_payload
from discovery_ingest.extract.llm.cloudflare_reasoning import message_content
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.payloads import Body
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.extract.llm.transport import CloudflareTransport
from discovery_ingest.llm_settings import LlmSettings

MAX_TOKENS = 8000
"""The output limit of one call; the reasoning tokens count against it, as in the linking probe."""


class WorkersAiChatModel:
    """Ask one Workers AI chat model one question at temperature 0 and return the text of its answer."""

    def __init__(
        self,
        settings: LlmSettings,
        model: str,
        *,
        http: httpx.Client | None = None,
        throttle: Throttle | StartPacer | None = None,
    ) -> None:
        """Wire the transport from ``settings`` and name the ``model``; missing credentials raise :class:`ValueError`."""
        self._transport = CloudflareTransport(settings, http=http, throttle=throttle)
        self._model = model

    def answer(self, system: str, user: str) -> str:
        """Return the answer text of one chat call; the transport's :class:`LlmError` propagates."""
        body: Body = {
            "model": self._model,
            "temperature": 0,
            "max_tokens": MAX_TOKENS,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        return _answer_text(self._transport.post("chat", body))


def _answer_text(response: httpx.Response) -> str:
    """Return ``message.content`` of a 2xx chat response; raise :class:`LlmInvalidOutput` when it is not readable."""
    payload = json_payload(response)
    if payload is None:
        raise LlmInvalidOutput("the naming model answered without a JSON body")
    return message_content(payload)
