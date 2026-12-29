"""Claim embedding tasks, embed them on Workers AI and post the vectors, until the policy or a limit stops the drain."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.extract.embedding.client import Embedder
from discovery_ingest.schemas import DrainReport
from discovery_ingest.usage import UsageCounter
from discovery_ingest.worker.drain_loop import Finish, drain_until_stop, monotonic
from discovery_ingest.worker.embed_batch import EmbedContext, run_embed_batch
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.report import build_report, remaining_of
from discovery_ingest.worker.tally import Tally


@dataclass(frozen=True, slots=True)
class EmbedDeps:
    """The machine client, the embedding client and model, and the optional clock of one drain."""

    client: DiscoveryIngestClient
    embedder: Embedder
    model: str
    clock: Callable[[], float] = monotonic


def _report(deps: EmbedDeps, tally: Tally, finish: Finish) -> DrainReport:
    return build_report(tally, finish, remaining_of(lambda: deps.client.embeddings.summary(deps.model).pending_ready))


def run_embed_drain(deps: EmbedDeps, policy: DrainPolicy) -> DrainReport:
    """Claim, embed and complete batches until ``policy`` says to stop; return the report.

    A quota stop releases the batch in hand, so no attempt is consumed; the report counts a ``stale`` vector (the text
    changed meanwhile) as completed, because the API has queued the new text.
    """
    usage, tally = UsageCounter(), Tally()
    ctx = EmbedContext(deps.client, deps.embedder, usage, policy, deps.model)
    finish = drain_until_stop(lambda: run_embed_batch(ctx, tally), policy, deps.clock)
    tally.neurons_used = round(usage.neurons, 1)
    return _report(deps, tally, finish)
