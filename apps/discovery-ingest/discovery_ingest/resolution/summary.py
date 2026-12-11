"""Ask the verdict model for a summary of a document's excerpts; keep the summary only when the guard passes."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, ValidationError

from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.summary_guard import guard_summary
from discovery_ingest.resolution.summary_prompt import build_summary_request


class SummaryReply(BaseModel):
    """The one field the summary prompt asks the model to answer with: the German summary text."""

    model_config = ConfigDict(extra="forbid")

    summary: str


def synthesise_summary(llm: VerdictModel, excerpts: Sequence[str]) -> str | None:
    """Return the guarded summary of ``excerpts``, or ``None`` when the answer is unreadable or breaks the guard.

    ``None`` keeps the document at rung 1. A failed call raises its :class:`~discovery_ingest.extract.llm.errors.LlmError`.
    """
    try:
        result = llm.answer(build_summary_request(excerpts))
    except LlmInvalidOutput:
        return None
    reply = _parse_summary(result.parsed_json)
    return None if reply is None else guard_summary(reply, excerpts)


def _parse_summary(text: str) -> str | None:
    """Return the summary in ``text``, or ``None`` when ``text`` is not one JSON object with exactly a ``summary``."""
    try:
        return SummaryReply.model_validate_json(text).summary
    except ValidationError:
        return None
