"""How a packet gets its verdict: from the model, or an abstain without one."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from discovery_ingest.extract.llm.errors import LlmError, LlmInvalidOutput
from discovery_ingest.extract.llm.prices import actual_neurons
from discovery_ingest.resolution.adapter import VerdictModel
from discovery_ingest.resolution.models import ClaimedPacket
from discovery_ingest.resolution.prompt import ResolveRequest, build_request
from discovery_ingest.resolution.refusal import refuse
from discovery_ingest.resolution.reply import parse_reply
from discovery_ingest.resolution.verdict import VerdictUnion, abstain_verdict, verdict_for
from discovery_ingest.usage import UsageCounter
from discovery_ingest.worker.tally import Tally


class Adjudicator(Protocol):
    """Decide the verdicts of the packets of one drain and write what the drain spent into the tally."""

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion | None:
        """Return the verdict of ``packet``, or ``None`` when its call failed and the packet keeps its lease."""
        ...

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this drain spent into ``tally``."""
        ...


class ModelAdjudicator:
    """Ask the model for each packet and count the neurons each call cost."""

    def __init__(self, *, llm: VerdictModel, usage: UsageCounter) -> None:
        """Keep the model and the run's usage counter."""
        self._llm = llm
        self._usage = usage

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion | None:
        """Return the verdict the model gives for ``packet``, counting the call."""
        request = build_request(packet)
        tally.llm_calls += 1
        return self._decide(request, [doc.document_id for doc in packet.documents])

    def _decide(self, request: ResolveRequest, offered: list[UUID]) -> VerdictUnion | None:
        """Map one call's outcome to a verdict: an unreadable answer abstains, a refused call gives none."""
        try:
            result = self._llm.answer(request)
        except LlmInvalidOutput:
            return verdict_for(None, offered)
        except LlmError as err:
            refuse(err)
            return None
        self._usage.count_neurons(actual_neurons(result))
        return verdict_for(parse_reply(result.parsed_json), offered)

    def settle_tally(self, tally: Tally) -> None:
        """Write the neurons this run spent into ``tally``."""
        tally.neurons_used = round(self._usage.neurons, 1)


class AbstainAdjudicator:
    """Give every packet the abstain verdict without a model call; the API then keeps each candidate as its own document."""

    def verdict(self, packet: ClaimedPacket, tally: Tally) -> VerdictUnion:
        """Return abstain for ``packet``; no model is called."""
        return abstain_verdict()

    def settle_tally(self, tally: Tally) -> None:
        """Write nothing: no neuron is spent."""
