"""``translate drain --unit snapshot``: the engine, the page drain and the report."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import httpx

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.operations.translate_drain import build_translation_engine
from discovery_ingest.schemas import MAX_SNAPSHOT_BATCH, DrainReport
from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.engine_run import EngineRun
from discovery_ingest.translation.settings import load_translation_settings
from discovery_ingest.worker.drain_loop import drain_until_stop, monotonic
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.report import build_report, remaining_of
from discovery_ingest.worker.run import run_recorded
from discovery_ingest.worker.snapshot_batch import SnapshotContext, run_snapshot_batch
from discovery_ingest.worker.tally import Tally

SNAPSHOT_MIN_INTERVAL_SECONDS: Final = 1.0


@dataclass(frozen=True, slots=True)
class SnapshotOptions:
    """The bounds of one snapshot drain as the operator gave them: pages per claim (at most five) and how many claims."""

    max_tasks: int = MAX_SNAPSHOT_BATCH
    max_batches: int = 1
    time_budget_seconds: float | None = None

    def policy(self) -> DrainPolicy:
        """Return the validated policy, or raise :class:`ValueError` naming the bound that is out of range."""
        if not 1 <= self.max_tasks <= MAX_SNAPSHOT_BATCH:
            raise ValueError(f"max_tasks must be between 1 and {MAX_SNAPSHOT_BATCH} for snapshot pages")
        return DrainPolicy(
            max_tasks=self.max_tasks, max_batches=self.max_batches, time_budget_seconds=self.time_budget_seconds
        )


@dataclass(frozen=True, slots=True)
class SnapshotDeps:
    """The machine client, the engine and the clock of the time budget of one drain."""

    client: DiscoveryIngestClient
    engine: TranslationEngine
    clock: Callable[[], float] = monotonic


def run_snapshot_drain(deps: SnapshotDeps, policy: DrainPolicy) -> DrainReport:
    """Claim, translate and settle page batches until ``policy`` or a stop ends the drain; return the report."""
    run, tally = EngineRun(deps.engine), Tally()
    ctx = SnapshotContext(deps.client, deps.engine.name, run, policy, tally)
    finish = drain_until_stop(lambda: run_snapshot_batch(ctx), policy, deps.clock)
    tally.neurons_used, tally.tokens_used, tally.characters_used = run.neurons, run.tokens, run.characters
    return build_report(tally, finish, remaining_of(lambda: deps.client.snapshots.summary().pending_ready))


def run_snapshot(options: SnapshotOptions, client: DiscoveryIngestClient) -> DrainReport:
    """Build the engine ``TRANSLATION_ENGINE`` names, then run the snapshot drain as a ``snapshot_translate`` run."""
    policy = options.policy()
    settings = load_translation_settings()
    with httpx.Client(trust_env=True) as http:
        engine = build_translation_engine(settings, http, SNAPSHOT_MIN_INTERVAL_SECONDS)
        deps = SnapshotDeps(client, engine)
        return run_recorded(client, "snapshot_translate", lambda: run_snapshot_drain(deps, policy))
