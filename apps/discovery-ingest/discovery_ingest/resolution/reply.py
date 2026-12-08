"""Parse a model's answer into the reply the closed-set prompt asks for; anything else parses to ``None``."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, ValidationError


class Reply(BaseModel):
    """The one field the prompt asks the model to answer with: a document id from the packet, or ``none``."""

    model_config = ConfigDict(extra="forbid")

    document_id: str


def parse_reply(text: str) -> Reply | None:
    """Return the reply in ``text``, or ``None`` when ``text`` is not JSON with exactly one ``document_id``."""
    try:
        return Reply.model_validate_json(text)
    except ValidationError:
        return None
