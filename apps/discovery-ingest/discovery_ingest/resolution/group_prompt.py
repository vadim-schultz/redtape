"""The group-label prompt: a versioned, closed-set request whose answer names one offered title, or none."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

from discovery_ingest.json_types import JsonSchema, JsonValue
from discovery_ingest.resolution.prompt import MAX_TOKENS, TEMPERATURE, ResolveRequest
from discovery_ingest.resolution.verdict import NONE_REPLY

GROUP_PROMPT_VERSION: Final = "group-v1"
"""The wording version of the label prompt; a stored label names the prompt that proposed it."""

SYSTEM: Final = (
    f"Prompt {GROUP_PROMPT_VERSION}. Name the listed title that best describes a group of sibling documents. "
    'Answer with one JSON object {"label": "<title>"}: one of the listed titles, or "none" when none describes the '
    "group. Use only the listed titles."
)


class GroupReply(BaseModel):
    """The one field the label prompt asks the model to answer with: an offered title, or ``none``."""

    model_config = ConfigDict(extra="forbid")

    label: str


def build_group_request(titles: Sequence[str]) -> ResolveRequest:
    """Return the request that asks the model to label a group, choosing among ``titles`` only."""
    offered = list(dict.fromkeys(titles))
    listed = "\n".join(f"- {title}" for title in offered)
    return ResolveRequest(
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Documents:\n{listed}"},
        ],
        json_schema=_label_schema([*offered, NONE_REPLY]),
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
    )


def parse_group_label(text: str, titles: Sequence[str]) -> str | None:
    """Return the label in ``text`` when it names one of ``titles``; return None for ``none``, an unknown label or a bad reply.

    A None result is an abstain: the group keeps no label, and no label is invented.
    """
    try:
        reply = GroupReply.model_validate_json(text)
    except ValidationError:
        return None
    if reply.label == NONE_REPLY or reply.label not in titles:
        return None
    return reply.label


def _label_schema(choices: list[str]) -> JsonSchema:
    """Return the JSON schema that admits exactly one object whose ``label`` is one of ``choices``."""
    allowed: list[JsonValue] = [*choices]
    return {
        "type": "object",
        "properties": {"label": {"type": "string", "enum": allowed}},
        "required": ["label"],
        "additionalProperties": False,
    }
