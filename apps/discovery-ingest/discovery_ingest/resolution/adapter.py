"""The verdict model as the resolution worker uses it: one request in, one provider answer out."""

from __future__ import annotations

from typing import Protocol

from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.resolution.prompt import ResolveRequest


class VerdictModel(Protocol):
    """Answer one closed-set request; every failure raises an :class:`~discovery_ingest.extract.llm.errors.LlmError`."""

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Return the model's answer to ``request``."""
        ...
