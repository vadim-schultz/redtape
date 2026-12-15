"""The summary prompt ``summary-v1``: a closed packet of excerpts, answered as one German summary at temperature 0."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from discovery_ingest.json_types import JsonSchema
from discovery_ingest.resolution.prompt import ResolveRequest

SUMMARY_PROMPT_VERSION: Final = "summary-v1"
"""The wording version; a stored summary names the prompt that wrote it."""
SUMMARY_MAX_CHARS: Final = 280
"""The most characters a summary may have; the guard rejects a longer one."""
SUMMARY_MAX_TOKENS: Final = 160
"""The output limit of one summary; 280 characters of German fit well within it."""
SUMMARY_TEMPERATURE: Final = 0.0
"""The sampling temperature of every summary call; the text must not vary between runs of the same excerpts."""

SYSTEM: Final = (
    f"Prompt {SUMMARY_PROMPT_VERSION}. Write one German summary of at most {SUMMARY_MAX_CHARS} characters of the "
    "administrative procedure that the listed excerpts describe. Use only the listed excerpts. State no number, name "
    'or date that they do not contain. Answer with one JSON object {"summary": "<text>"}.'
)


def build_summary_request(excerpts: Sequence[str]) -> ResolveRequest:
    """Return the request that asks for a summary of ``excerpts``, and only of them."""
    listed = "\n".join(f"- {text}" for text in excerpts)
    return ResolveRequest(
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Excerpts:\n{listed}"}],
        json_schema=_summary_schema(),
        temperature=SUMMARY_TEMPERATURE,
        max_tokens=SUMMARY_MAX_TOKENS,
    )


def _summary_schema() -> JsonSchema:
    """Return the JSON schema that admits exactly one object with a string ``summary``."""
    return {
        "type": "object",
        "properties": {"summary": {"type": "string"}},
        "required": ["summary"],
        "additionalProperties": False,
    }
