"""The chooser: one question to one model, its ids read, and one repair ask when no ids come back (D2, step 5)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from discovery_ingest.extract.llm.errors import LlmInvalidOutput, LlmRequestError
from discovery_ingest.linking.prompts import SYSTEM, user_message
from discovery_ingest.linking.reply import parse_ids

FIRST_TOKENS = 4096
"""The output limit of the first ask."""
REPAIR_TOKENS = 16000
"""The output limit of the repair ask, when the first reply held no ids (the probe's ``retry.py``)."""


class ChatPort(Protocol):
    """A chat model that answers one system and one user message with text."""

    def answer(self, model: str, system: str, user: str, *, max_tokens: int) -> str:
        """Return the text of the answer; a failed request raises its typed error."""
        ...


class Chooser(Protocol):
    """One model that names the candidate names an entry asks for."""

    model: str
    """The name of the Workers AI model; a link records it."""

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Return the 1-based numbers of the chosen names, or ``None`` for an invalid reply."""
        ...


class CloudflareChooser:
    """Ask one Workers AI chat model with the probe prompt; a failed request without a retry is an invalid reply."""

    def __init__(self, chat: ChatPort, *, model: str) -> None:
        """Keep the chat adapter and the model name the question goes to."""
        self._chat = chat
        self.model = model

    def choose(self, entry: str, names: Sequence[str]) -> tuple[int, ...] | None:
        """Return the chosen numbers, asking once more when the first reply holds no ids; ``None`` when both do not."""
        user = user_message(entry, names)
        for max_tokens in (FIRST_TOKENS, REPAIR_TOKENS):
            text = self._ask(user, max_tokens)
            if text is None:
                return None
            ids = parse_ids(text, len(names))
            if ids is not None:
                return ids
        return None

    def _ask(self, user: str, max_tokens: int) -> str | None:
        """Return the answer text, or ``None`` when the request failed without a retry; a stop error propagates."""
        try:
            return self._chat.answer(self.model, SYSTEM, user, max_tokens=max_tokens)
        except LlmRequestError as err:
            if err.retryable:
                raise
            return None
        except LlmInvalidOutput:
            return None
