"""The description prompt ``item-description-v1``: one German description of an item, from its excerpts (D3a, step 4)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

DESCRIPTION_PROMPT_VERSION: Final = "item-description-v1"
"""The wording version; a stored description names the prompt that wrote it."""
DESCRIPTION_MAX_CHARS: Final = 280
"""The most characters a description may have; the API refuses a longer one."""

SYSTEM: Final = (
    f"Prompt {DESCRIPTION_PROMPT_VERSION}. Write one German description of at most {DESCRIPTION_MAX_CHARS} "
    "characters of the document or task that the name gives, from the listed excerpts only. Say what it is for "
    "and which service needs it. State no number, name or date that the excerpts do not contain. Answer with one "
    'JSON object {"description": "<text>"}.'
)


class DescriptionReply(BaseModel):
    """The one field the description prompt asks the model to answer with: the German description."""

    model_config = ConfigDict(extra="forbid")

    description: str


def describe_prompts(name: str, excerpts: Sequence[str]) -> tuple[str, str]:
    """Return the system and the user prompt that ask for the description of ``name`` from ``excerpts`` only."""
    listed = "\n".join(f"- {text}" for text in excerpts)
    return SYSTEM, f"Name: {name}\n\nExcerpts:\n{listed}"


def parse_description(text: str) -> str | None:
    """Return the description in ``text``, or ``None`` when ``text`` is not one JSON object with exactly a ``description``."""
    try:
        return DescriptionReply.model_validate_json(text).description
    except ValidationError:
        return None
