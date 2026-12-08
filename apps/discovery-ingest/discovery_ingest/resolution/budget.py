"""Neuron reservations for one model call, shared by the embedding and the resolution workers."""

from __future__ import annotations

from discovery_ingest.extract.llm.meter import Denied, LedgerUnavailable, NeuronMeter, Reservation
from discovery_ingest.resolution.prompt import ResolveRequest
from discovery_ingest.worker.llm_answer import denial_reason
from discovery_ingest.worker.stop import StopDrain


def grant_or_stop(answer: Reservation | Denied | LedgerUnavailable) -> Reservation:
    """Return the granted reservation, or raise :class:`StopDrain` with ``llm_budget`` saying why neurons ran out."""
    if isinstance(answer, Reservation):
        return answer
    raise StopDrain("llm_budget", denial_reason(answer))


def reserve_for_call(meter: NeuronMeter, model: str, request: ResolveRequest) -> Reservation:
    """Reserve the estimate of one call; a ledger that stopped answering is dropped once and the run budget carries on."""
    answer = meter.reserve(model, request.input_chars, request.max_tokens)
    if isinstance(answer, LedgerUnavailable):
        meter.stop_using_ledger()
        answer = meter.reserve(model, request.input_chars, request.max_tokens)
    return grant_or_stop(answer)


def ensure_run_budget(meter: NeuronMeter) -> None:
    """Raise :class:`StopDrain` with ``llm_budget`` when the run's neurons are spent, before a claim leases packets."""
    if meter.remaining_neurons > 0:
        return
    raise StopDrain("llm_budget", denial_reason(Denied(reason="run_budget")))
