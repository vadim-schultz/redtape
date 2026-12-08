"""How a packet gets its verdict: the model under the neuron meter."""

from __future__ import annotations

from typing import Protocol

from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.meter import NeuronMeter, Reservation
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.budget import reserve_for_call
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import ResolveRequest, build_request
from discovery_ingest.resolution.reply import Reply, parse_reply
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
        reservation = reserve_for_call(self._meter, self._model, request.input_chars, request.max_tokens)
        tally.llm_calls += 1
        reply = self._reply(request, reservation)
        return verdict_for(reply, [doc.document_id for doc in packet.documents])

    def _reply(self, request: ResolveRequest, reservation: Reservation) -> Reply | None:
        """Return the parsed reply of one call; ``None`` when the answer is unreadable, and then nothing settles."""
        try:
            result = self._llm.answer(request)
        except LlmInvalidOutput:
            return None
        self._meter.settle(reservation, result)
        return parse_reply(result.parsed_json)

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this run spent and whether the ledger went silent into ``tally``."""
        tally.neurons_used = round(self._meter.used_neurons, 1)
        tally.ledger_unavailable = self._meter.ledger_unavailable
