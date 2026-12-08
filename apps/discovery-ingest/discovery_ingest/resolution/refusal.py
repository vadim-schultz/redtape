"""What a failed verdict call means: a quota or credential error stops the drain, any other failure leaves the packet unposted."""

from __future__ import annotations

import sys

from discovery_ingest.extract.llm.errors import LlmAuthError, LlmError, LlmQuotaExceeded
from discovery_ingest.extract.llm.meter import NeuronMeter, Reservation
from discovery_ingest.worker.stop import StopDrain


def refuse(meter: NeuronMeter, reservation: Reservation, err: LlmError) -> None:
    """Refund the reservation of a failed call, then raise the drain's stop for a quota or credential error.

    A request the provider refused was not billed, so its reservation is given back. Any other failure returns: the
    packet gets no verdict and its lease runs out.
    """
    meter.refund(reservation)
    match err:
        case LlmQuotaExceeded():
            raise _quota_stop(meter, err) from err
        case LlmAuthError():
            raise _auth_stop(err) from err
        case _:
            _report_unanswered(err)


def _quota_stop(meter: NeuronMeter, err: LlmQuotaExceeded) -> StopDrain:
    meter.exhaust()
    return StopDrain("llm_quota", str(err))


def _auth_stop(err: LlmAuthError) -> StopDrain:
    return StopDrain("error", f"Cloudflare rejected the Workers AI credentials: {err}")


def _report_unanswered(err: LlmError) -> None:
    print(f"resolution packet left without a verdict: {err}", file=sys.stderr)
