"""Summary synthesis, worker side: a closed packet of excerpts, one German summary at temperature 0, and a guard."""

from __future__ import annotations

import json

import pytest
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.resolution.summary import synthesise_summary
from discovery_ingest.resolution.summary_prompt import SUMMARY_PROMPT_VERSION

from resolve_fakes import ScriptedModel

EXCERPTS = [
    "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt.",
    "Die Gebühr wird bei der Antragstellung in bar oder per Karte bezahlt.",
]
GROUNDED = "Der Antrag auf einen Reisepass kostet 45 Euro und wird beim Bürgeramt gestellt."


def test_grounded_german_summary_is_returned_at_temperature_zero() -> None:
    """summary synthesis · a grounded German summary comes back as text, asked at temperature 0 over the listed excerpts."""
    model = ScriptedModel(json.dumps({"summary": GROUNDED}))

    summary = synthesise_summary(model, EXCERPTS)

    [request] = model.requests
    assert summary == GROUNDED
    assert request.temperature == 0
    assert SUMMARY_PROMPT_VERSION in request.messages[0]["content"]
    assert all(excerpt in request.messages[1]["content"] for excerpt in EXCERPTS)
    assert request.json_schema["required"] == ["summary"]


def test_summary_with_an_invented_number_is_rejected() -> None:
    """summary synthesis · a summary that states a number no excerpt contains is rejected, and no summary comes back."""
    invented = "Der Antrag auf einen Reisepass kostet 90 Euro und wird beim Bürgeramt gestellt."
    model = ScriptedModel(json.dumps({"summary": invented}))

    assert synthesise_summary(model, EXCERPTS) is None


@pytest.mark.parametrize(
    "summary",
    [
        "Der Antrag auf einen Reisepass kostet 45 Euro und wird in Hamburg gestellt.",
        "Der Antrag kostet 45 Euro und wird beim Bürgeramt gestellt. " * 5,
        "Der Antrag costs 45 Euro and is submitted at the Bürgeramt.",
        "Der Antrag kostet 45 Euro.",
    ],
    ids=["invented-proper-noun", "too-long", "english-output", "too-short"],
)
def test_summary_that_breaks_one_rule_is_rejected(summary: str) -> None:
    """summary synthesis · a summary that breaks one guard rule (proper noun, length, language) is rejected."""
    model = ScriptedModel(json.dumps({"summary": summary}))

    assert synthesise_summary(model, EXCERPTS) is None


@pytest.mark.parametrize(
    "reply",
    [
        "Der Antrag kostet 45 Euro.",
        json.dumps({"summary": GROUNDED, "note": "extra"}),
        LlmInvalidOutput("the answer is not JSON"),
    ],
    ids=["not-json", "extra-key", "invalid-output"],
)
def test_unreadable_reply_returns_no_summary(reply: str | LlmInvalidOutput) -> None:
    """summary synthesis · a reply that is not exactly one JSON object with a summary yields no summary."""
    model = ScriptedModel(reply)

    assert synthesise_summary(model, EXCERPTS) is None
