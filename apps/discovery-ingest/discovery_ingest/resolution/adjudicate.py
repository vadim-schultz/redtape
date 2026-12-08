"""How a packet gets its verdict: the model under the neuron meter."""

from __future__ import annotations

from typing import Protocol

from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.meter import NeuronMeter
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.budget import reserve_for_call
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import ResolveRequest, build_request
from discovery_ingest.resolution.reply import parse_reply
from discovery_ingest.resolution.verdict import VerdictUnion, verdict_for
from discovery_ingest.worker.tally import Tally


class Adjudicator(Protocol):
    """Decide the verdict of one packet and write what the drain spent into the tally."""

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion:
        """Return the verdict of ``packet``; raise :class:`StopDrain` when a limit ends the drain."""
        ...

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this drain spent and whether the ledger went silent into ``tally``."""
        ...


class ModelAdjudicator:
    """Ask the model for each packet, reserve the neurons of the call first and settle them to the reported cost."""

    def __init__(self, *, llm: VerdictModel, meter: NeuronMeter, model: str) -> None:
        """Keep the model, the run's neuron meter and the model id whose price each reservation uses."""
        self._llm = llm
        self._meter = meter
        self._model = model

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion:
        """Return the verdict the model gives for ``packet``, having reserved and then settled its neurons."""
        request = build_request(packet)
        offered = [doc.document_id for doc in packet.documents]
        reservation = reserve_for_call(self._meter, self._model, request.input_chars, request.max_tokens)
        tally.llm_calls += 1
        result = self._answer(request)
        if result is None:
            return verdict_for(None, offered)
        self._meter.settle(reservation, result)
        return verdict_for(parse_reply(result.parsed_json), offered)

    def _answer(self, request: ResolveRequest) -> LlmResult | None:
        """Return the model's answer, or ``None`` when the answer is unreadable (the call was billed, so nothing settles)."""
        try:
            return self._llm.answer(request)
        except LlmInvalidOutput:
            return None

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this run spent and whether the ledger went silent into ``tally``."""
        tally.neurons_used = round(self._meter.used_neurons, 1)
        tally.ledger_unavailable = self._meter.ledger_unavailable
