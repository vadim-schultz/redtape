"""How a packet gets its verdict: the model under the neuron meter."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from discovery_ingest.extract.llm.errors import LlmError, LlmInvalidOutput
from discovery_ingest.extract.llm.meter import NeuronMeter, Reservation
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.budget import ensure_run_budget, reserve_for_call
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import ResolveRequest, build_request
from discovery_ingest.resolution.refusal import refuse
from discovery_ingest.resolution.reply import parse_reply
from discovery_ingest.resolution.verdict import VerdictUnion, abstain_verdict, verdict_for
from discovery_ingest.worker.tally import Tally


class Adjudicator(Protocol):
    """Decide the verdicts of the packets of one drain and write what the drain spent into the tally."""

    def before_claim(self) -> None:
        """Raise :class:`StopDrain` when the drain may claim no more packets."""
        ...

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion | None:
        """Return the verdict of ``packet``, or ``None`` when its call failed and the packet keeps its lease."""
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

    def before_claim(self) -> None:
        """Raise :class:`StopDrain` when the run's neurons are spent, so no packet is leased without a call."""
        ensure_run_budget(self._meter)

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion | None:
        """Return the verdict the model gives for ``packet``, having reserved and then settled its neurons."""
        request = build_request(packet)
        reservation = reserve_for_call(self._meter, self._model, request.input_chars, request.max_tokens)
        tally.llm_calls += 1
        return self._decide(request, reservation, [doc.document_id for doc in packet.documents])

    def _decide(self, request: ResolveRequest, reservation: Reservation, offered: list[UUID]) -> VerdictUnion | None:
        """Map one call's outcome to a verdict: an unreadable answer abstains, a refused call gives none."""
        try:
            result = self._llm.answer(request)
        except LlmInvalidOutput:
            return verdict_for(None, offered)
        except LlmError as err:
            refuse(self._meter, reservation, err)
            return None
        self._meter.settle(reservation, result)
        return verdict_for(parse_reply(result.parsed_json), offered)

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this run spent and whether the ledger went silent into ``tally``."""
        tally.neurons_used = round(self._meter.used_neurons, 1)
        tally.ledger_unavailable = self._meter.ledger_unavailable


class AbstainAdjudicator:
    """Give every packet the abstain verdict without a model call; the API then keeps each candidate as its own document."""

    def before_claim(self) -> None:
        """Never stop: an abstain spends no neurons, so no claim is refused."""

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion:
        """Return abstain for ``packet``; no model is called and no neuron is reserved."""
        return abstain_verdict()

    def settle_tally(self, tally: Tally) -> None:
        """Write nothing: no neuron is spent and the ledger is never read."""
