"""resolve adapter: one Workers AI call at temperature 0 with the closed-set schema; an answer that is not JSON is invalid."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.resolution.adapter import ResolveModelClient
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import build_request

from llm_transport import settings, success
from resolve_fakes import MODEL, packet


def _client(handler: httpx.MockTransport) -> ResolveModelClient:
    http = httpx.Client(transport=handler)
    return ResolveModelClient(settings(), model=MODEL, http=http, pacer=StartPacer(0.0))


def test_adapter_sends_temperature_zero_with_the_closed_schema() -> None:
    """resolve adapter · the body carries temperature 0, the request messages and its JSON schema; the answer comes back."""
    sent: list[dict[str, Any]] = []
    answer = json.dumps({"document_id": "none"})

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return success(answer)

    request = build_request(ClaimedPacket.model_validate(packet(0, [0, 1])))
    result = _client(httpx.MockTransport(handler)).answer(request)

    [body] = sent
    assert body["temperature"] == 0
    assert body["messages"] == [dict(message) for message in request.messages]
    assert body["response_format"]["json_schema"]["required"] == ["document_id"]
    assert result.parsed_json == answer and result.model == MODEL


def test_adapter_non_json_answer_raises_invalid_output() -> None:
    """resolve adapter · an answer that is not JSON raises LlmInvalidOutput, so the batch can abstain."""

    def handler(_request: httpx.Request) -> httpx.Response:
        return success("Sure, the first one.")

    request = build_request(ClaimedPacket.model_validate(packet(0, [0, 1])))
    with pytest.raises(LlmInvalidOutput, match="not valid JSON"):
        _client(httpx.MockTransport(handler)).answer(request)
