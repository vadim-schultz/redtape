"""The llm_extract part of a drain: the handler that calls the model and the counter of what it used."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from discovery_ingest.schemas import DiscoveryTaskKind
from discovery_ingest.usage import UsageCounter
from discovery_ingest.worker.batch import TaskHandler
from discovery_ingest.worker.llm_extract import AfterExtract, LlmExtractHandler
from discovery_ingest.worker.llm_runtime import LlmResources
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.tally import Tally


@dataclass(frozen=True, slots=True)
class LlmDrain:
    """The handler of ``llm_extract`` and the counter of what its calls used."""

    handler: LlmExtractHandler
    usage: UsageCounter

    def handlers(self) -> Mapping[DiscoveryTaskKind, TaskHandler]:
        """Return the kind-to-handler entry of this drain."""
        return {"llm_extract": self.handler}

    def record(self, tally: Tally) -> None:
        """Copy the neurons spent and the model calls made into ``tally``."""
        tally.neurons_used = round(self.usage.neurons, 1)
        tally.llm_calls = self.usage.llm_calls


def open_llm_drain(policy: DrainPolicy, llm: LlmResources | None, after_extract: AfterExtract) -> LlmDrain | None:
    """Return the llm part of a drain, or ``None`` when the policy drains no llm kind."""
    if not policy.drains_llm_kinds:
        return None
    if llm is None:
        raise ValueError("LLM resources are required to drain llm_extract")
    usage = UsageCounter()
    return LlmDrain(LlmExtractHandler(llm, usage, after_extract), usage)
