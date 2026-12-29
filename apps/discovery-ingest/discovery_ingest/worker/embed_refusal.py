"""What a failed embedding call means for its batch: a limit stops the drain, a provider error fails the tasks."""

from __future__ import annotations

from discovery_ingest.extract.llm.errors import (
    LlmAuthError,
    LlmError,
    LlmInvalidOutput,
    LlmQuotaExceeded,
    LlmRequestError,
)
from discovery_ingest.worker.lease_settle import Failure
from discovery_ingest.worker.stop import StopDrain


def refusal(err: LlmError) -> Failure:
    """Return the failure of a batch the provider refused, or raise the :class:`StopDrain` that ends the drain."""
    match err:
        case LlmQuotaExceeded():
            raise StopDrain("llm_quota", str(err)) from err
        case LlmAuthError():
            raise StopDrain("error", f"Cloudflare rejected the Workers AI credentials: {err}") from err
        case LlmRequestError():
            return Failure(str(err), retryable=err.retryable)
        case LlmInvalidOutput():
            return Failure(str(err), retryable=True)
        case _:
            raise err
