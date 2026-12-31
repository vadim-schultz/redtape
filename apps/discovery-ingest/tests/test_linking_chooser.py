"""One model chooses the offered names of an entry: the probe prompt, the reply, the retry and the failure mode (D2, step 5)."""

from __future__ import annotations

import ast
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
import pytest
from discovery_ingest.extract.llm.errors import LlmInvalidOutput, LlmQuotaExceeded, LlmRequestError
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.linking.chat import CloudflareChat
from discovery_ingest.linking.chooser import CloudflareChooser
from discovery_ingest.linking.prompts import SYSTEM, user_message
from discovery_ingest.linking.reply import parse_ids
from discovery_ingest.linking.settings import LinkSettings

PROBE_RUN = Path(__file__).resolve().parents[3] / ".plans" / "regional-coverage" / "probes" / "linking" / "run.py"
ENTRY = "Personalausweis oder Reisepass"
NAMES = ["Personalausweis", "Reisepass", "Meldebescheinigung"]


class FakeChat:
    """Answer each call with the next scripted text, or raise the scripted error; a call past the script fails."""

    def __init__(self, script: Sequence[str | Exception]) -> None:
        self._script = list(script)
        self.calls: list[dict[str, Any]] = []

    def answer(self, model: str, system: str, user: str, *, max_tokens: int) -> str:
        """Record the call and return or raise its scripted outcome."""
        self.calls.append({"model": model, "system": system, "user": user, "max_tokens": max_tokens})
        if not self._script:
            raise AssertionError("the model was called more often than the test planned")
        outcome = self._script.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _probe_system_prompt() -> str:
    """Return the SYSTEM constant of the probe's ``run.py``, read without importing it."""
    tree = ast.parse(PROBE_RUN.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SYSTEM" for t in node.targets):
            value = ast.literal_eval(node.value)
            assert isinstance(value, str)
            return value
    raise AssertionError("the probe defines no SYSTEM constant")


def test_chooser_sends_the_probe_prompt_and_reads_ids() -> None:
    """Happy path: the finder gets the probe prompt, the entry and the numbered names, and its ids are read."""
    chat = FakeChat(['Antwort: {"ids": [1]}'])

    ids = CloudflareChooser(chat, model="@cf/finder").choose(ENTRY, NAMES)

    assert ids == (1,)
    assert chat.calls == [
        {
            "model": "@cf/finder",
            "system": SYSTEM,
            "user": "Entry: Personalausweis oder Reisepass\n\nDocuments:\n1. Personalausweis\n2. Reisepass\n3. Meldebescheinigung",
            "max_tokens": 4096,
        }
    ]
    assert user_message(ENTRY, NAMES) == chat.calls[0]["user"]


def test_system_prompt_is_the_probe_prompt() -> None:
    """Happy path: the prompt in the code is the probe's SYSTEM, copied without change."""
    assert _probe_system_prompt() == SYSTEM


def test_reply_without_ids_is_retried_once_then_invalid() -> None:
    """Negative path: an answer with no ids is asked again with 16,000 tokens, and a second such answer is invalid."""
    chat = FakeChat(["I cannot tell.", "Still no object."])

    ids = CloudflareChooser(chat, model="@cf/finder").choose(ENTRY, NAMES)

    assert ids is None
    assert [call["max_tokens"] for call in chat.calls] == [4096, 16000]


def test_a_failed_request_is_invalid_without_a_second_call() -> None:
    """Negative path: a request that fails without a retry is an invalid reply, and the model is asked once."""
    chat = FakeChat([LlmRequestError("HTTP 400 bad request", retryable=False)])

    ids = CloudflareChooser(chat, model="@cf/finder").choose(ENTRY, NAMES)

    assert ids is None
    assert len(chat.calls) == 1


def test_a_quota_error_stops_the_chooser() -> None:
    """Negative path: a quota error is not an answer; it propagates so that the run stops."""
    chat = FakeChat([LlmQuotaExceeded("daily allowance used up")])

    with pytest.raises(LlmQuotaExceeded):
        CloudflareChooser(chat, model="@cf/finder").choose(ENTRY, NAMES)


def test_reply_keeps_the_last_ids_object_and_drops_numbers_outside_the_list() -> None:
    """Happy and negative path: the last object with ids is read, and a number outside the list is dropped."""
    text = 'first {"ids": [3]} then {"ids": [2, 9, 2]}'

    assert parse_ids(text, len(NAMES)) == (2,)
    assert parse_ids("no object here", len(NAMES)) is None


def _settings(monkeypatch: pytest.MonkeyPatch) -> LinkSettings:
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", "token-test")
    return LinkSettings()


def _chat_http(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler)


def test_chat_reads_the_content_of_the_chat_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: the adapter posts the chat body to the chat endpoint and returns the message content."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        content = {"choices": [{"message": {"content": '{"ids": [1]}'}, "finish_reason": "stop"}]}
        return httpx.Response(200, json=content)

    chat = CloudflareChat(_settings(monkeypatch), http=_chat_http(httpx.MockTransport(handler)), throttle=StartPacer(0))

    text = chat.answer("@cf/finder", "system", "user", max_tokens=4096)

    assert text == '{"ids": [1]}'
    body = json.loads(seen[0].content)
    assert seen[0].url.path == "/client/v4/accounts/account-test/ai/v1/chat/completions"
    assert body == {
        "model": "@cf/finder",
        "temperature": 0,
        "max_tokens": 4096,
        "messages": [{"role": "system", "content": "system"}, {"role": "user", "content": "user"}],
    }


def test_chat_tries_a_retryable_failure_three_times_then_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: a 503 is tried three times, then raised as a retryable error so that the run stops."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503, json={"errors": [{"code": 1000, "message": "unavailable"}]})

    chat = CloudflareChat(
        _settings(monkeypatch),
        http=_chat_http(httpx.MockTransport(handler)),
        throttle=StartPacer(0),
        pause=lambda _seconds: None,
    )

    with pytest.raises(LlmRequestError) as raised:
        chat.answer("@cf/finder", "system", "user", max_tokens=4096)

    assert raised.value.retryable is True
    assert len(calls) == 3


def test_an_answer_without_choices_is_invalid_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: a 200 answer with no choices is not usable output; the chooser treats it as an invalid reply."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"result": "no choices"})

    chat = CloudflareChat(_settings(monkeypatch), http=_chat_http(httpx.MockTransport(handler)), throttle=StartPacer(0))

    with pytest.raises(LlmInvalidOutput):
        chat.answer("@cf/finder", "system", "user", max_tokens=4096)
