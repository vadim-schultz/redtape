"""What a failed verdict call means: a quota or credential error stops the drain, any other failure leaves the packet unposted."""

from __future__ import annotations

import sys

from discovery_ingest.extract.llm.errors import LlmAuthError, LlmError, LlmQuotaExceeded
from discovery_ingest.worker.stop import workers_ai_stop


def refuse(err: LlmError) -> None:
    """Raise the drain's stop for a quota or credential error.

    Any other failure returns: the packet gets no verdict and its lease runs out.
    """
    if isinstance(err, LlmQuotaExceeded | LlmAuthError):
        raise workers_ai_stop(err) from err
    print(f"resolution packet left without a verdict: {err}", file=sys.stderr)
