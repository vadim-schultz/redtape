"""What a failed verdict call means: a quota or credential error stops the drain, any other failure leaves the packet unposted."""

from __future__ import annotations

import sys

from discovery_ingest.extract.llm.errors import LlmAuthError, LlmError, LlmQuotaExceeded
from discovery_ingest.worker.stop import StopDrain


def refuse(err: LlmError) -> None:
    """Raise the drain's stop for a quota or credential error.

    Any other failure returns: the packet gets no verdict and its lease runs out.
    """
    match err:
        case LlmQuotaExceeded():
            raise StopDrain("llm_quota", str(err)) from err
        case LlmAuthError():
            raise StopDrain("error", f"Cloudflare rejected the Workers AI credentials: {err}") from err
        case _:
            print(f"resolution packet left without a verdict: {err}", file=sys.stderr)
