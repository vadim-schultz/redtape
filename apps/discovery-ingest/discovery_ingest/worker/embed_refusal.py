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
from discovery_ingest.worker.stop import workers_ai_stop


def refusal(err: LlmError) -> Failure:
    """Return the failure of a batch the provider refused, or raise the :class:`~discovery_ingest.worker.stop.StopDrain` that ends the drain."""
    match err:
        case LlmQuotaExceeded() | LlmAuthError():
            raise workers_ai_stop(err) from err
        case LlmRequestError():
            return Failure(str(err), retryable=err.retryable)
        case LlmInvalidOutput():
            return Failure(str(err), retryable=True)
        case _:
            raise err
