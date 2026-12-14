"""K5: candidate model selection on the gold pages, and the reasoning answer read from message.content."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest
from discovery_ingest.browser.throttle import Throttle
from discovery_ingest.extract.llm.cloudflare_reasoning import REASONING_TOKEN_LIMIT, CloudflareReasoningClient
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.model_choice import GoldResult, ModelComparison, select_model

from llm_transport import ACCOUNT_ID, MESSAGES, SCHEMA, settings

CURRENT = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
CANDIDATE_GPT = "@cf/openai/gpt-oss-20b"
CANDIDATE_GEMMA = "@cf/google/gemma-4-26b-a4b-it"


def _gold(model: str, grounded: float, tags: float) -> GoldResult:
    """Return a gold result with the two gated numbers set and the reported ones fixed."""
    return GoldResult(
        model=model,
        grounded_rate=grounded,
        category_tag_agreement=tags,
        document_precision=0.64,
        document_recall=0.30,
    )


BASELINE = _gold(CURRENT, grounded=0.85, tags=0.51)


def test_selected_model_meets_the_category_gate_on_gold() -> None:
    """select_model · returns the candidate whose grounded rate and tag agreement do not drop below the current model."""
    passing = _gold(CANDIDATE_GPT, grounded=0.90, tags=0.60)
    failing = _gold(CANDIDATE_GEMMA, grounded=0.80, tags=0.70)

    assert select_model(ModelComparison(BASELINE, (failing, passing))) == passing


def test_model_below_gate_is_not_selected() -> None:
    """select_model · returns None and leaves the comparison unchanged when no candidate meets the gate."""
    grounding_drop = _gold(CANDIDATE_GEMMA, grounded=0.80, tags=0.70)
    tag_drop = _gold(CANDIDATE_GPT, grounded=0.99, tags=0.50)
    comparison = ModelComparison(BASELINE, (grounding_drop, tag_drop))

    assert select_model(comparison) is None
    assert comparison == ModelComparison(BASELINE, (grounding_drop, tag_drop))


def _chat(content: str | None, *, reasoning: str, finish_reason: str = "stop") -> httpx.Response:
    """A chat-completions answer: the answer in ``message.content`` and the reasoning beside it."""
    message = {"role": "assistant", "content": content, "reasoning_content": reasoning}
    body = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "model": CANDIDATE_GPT,
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": 1200, "completion_tokens": 340, "neurons": 12.5},
    }
    return httpx.Response(200, json=body)


def _reasoning_client(handler: Callable[[httpx.Request], httpx.Response]) -> CloudflareReasoningClient:
    """A reasoning client whose HTTP is ``handler`` and whose throttle never really sleeps."""
    throttle = Throttle(1.0, clock=lambda: 0.0, sleep=lambda _seconds: None)
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return CloudflareReasoningClient(settings(), model=CANDIDATE_GPT, http=http, throttle=throttle)


def test_reasoning_model_answer_is_read_from_message_content() -> None:
    """extract · the answer comes from message.content, not the reasoning, and the call uses the 2,048 token limit."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _chat('{"page_kind": "service"}', reasoning='{"page_kind": "form"}')

    result = _reasoning_client(handler).extract(MESSAGES, SCHEMA, max_tokens=900)

    request, body = seen[0], json.loads(seen[0].content)
    assert request.url.path == f"/client/v4/accounts/{ACCOUNT_ID}/ai/v1/chat/completions"
    assert body["model"] == CANDIDATE_GPT
    assert body["max_tokens"] == REASONING_TOKEN_LIMIT == 2048
    assert json.loads(result.parsed_json) == {"page_kind": "service"}
    assert (result.input_tokens, result.output_tokens, result.neurons) == (1200, 340, 12.5)


def test_truncated_reasoning_answer_fails_loudly() -> None:
    """extract · an answer cut at the token limit raises LlmInvalidOutput and nothing is parsed."""

    def handler(_request: httpx.Request) -> httpx.Response:
        return _chat('{"page_kind": "ser', reasoning="long reasoning", finish_reason="length")

    with pytest.raises(LlmInvalidOutput, match="token limit"):
        _reasoning_client(handler).extract(MESSAGES, SCHEMA, max_tokens=900)
