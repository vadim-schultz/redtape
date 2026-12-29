"""The signal a handler raises to end the drain: a limit or an infrastructure error, never a page problem."""

from __future__ import annotations

from discovery_ingest.extract.llm.errors import LlmAuthError, LlmQuotaExceeded
from discovery_ingest.schemas import StopReason


class StopDrain(Exception):
    """Release the in-flight and the unstarted tasks of the batch, then stop the drain with ``reason``."""

    def __init__(self, reason: StopReason, message: str = "") -> None:
        """Keep the stop ``reason`` and a human ``message`` for the report and the release call."""
        super().__init__(message or reason)
        self.reason: StopReason = reason


def workers_ai_stop(err: LlmQuotaExceeded | LlmAuthError) -> StopDrain:
    """Return the stop of a Workers AI refusal: a spent quota stops ``llm_quota``, rejected credentials stop ``error``."""
    if isinstance(err, LlmQuotaExceeded):
        return StopDrain("llm_quota", str(err))
    return StopDrain("error", f"Cloudflare rejected the Workers AI credentials: {err}")
