"""Claim translation tasks, translate them with the selected engine and post the text, until the policy or a limit stops the drain."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.schemas import DrainReport
from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.engine_run import EngineRun
from discovery_ingest.translation.glossary import DEFAULT_GLOSSARY_MODE, GlossaryMode
from discovery_ingest.translation.repair import Translator
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome
from discovery_ingest.translation_models import PriorityBand
from discovery_ingest.worker.drain_loop import Finish, drain_until_stop, monotonic
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.report import build_report, remaining_of
from discovery_ingest.worker.tally import Tally
from discovery_ingest.worker.translate_batch import TranslateContext, run_translate_batch


@dataclass(frozen=True, slots=True)
class TranslateDeps:
    """The machine client and the engine of one drain, its glossary mode and the clock of its time budget."""

    client: DiscoveryIngestClient
    engine: TranslationEngine
    clock: Callable[[], float] = monotonic
    glossary: GlossaryMode = DEFAULT_GLOSSARY_MODE


class CountedTranslator:
    """A translator that counts the calls the provider answered, and the auth mode they ran under, in the drain's tally."""

    def __init__(self, inner: Translator, tally: Tally) -> None:
        """Wrap ``inner`` and count into ``tally``; calls may come from several threads, so the count is locked."""
        self._inner = inner
        self._tally = tally
        self._lock = threading.Lock()

    @property
    def repairs(self) -> bool:
        """The wrapped translator's declaration: counting does not change it."""
        return self._inner.repairs

    def translate(self, batch: TranslationBatch) -> TranslationOutcome:
        """Translate through ``inner`` and count the answered call."""
        outcome = self._inner.translate(batch)
        with self._lock:
            self._tally.llm_calls += 1
            self._tally.auth_mode = outcome.auth or self._tally.auth_mode
        return outcome


def _report(deps: TranslateDeps, tally: Tally, finish: Finish) -> DrainReport:
    return build_report(tally, finish, remaining_of(lambda: deps.client.translations.summary().pending_ready))


def _drain(deps: TranslateDeps, policy: DrainPolicy, tally: Tally, run: EngineRun, band: PriorityBand) -> Finish:
    translator = CountedTranslator(run, tally)
    ctx = TranslateContext(deps.client, translator, deps.engine.name, policy, deps.engine.limits, deps.glossary, band)
    return drain_until_stop(lambda: run_translate_batch(ctx, tally), policy, deps.clock)


def run_translate_drain(deps: TranslateDeps, policy: DrainPolicy, *, band: PriorityBand | None = None) -> DrainReport:
    """Claim, translate and complete batches until ``policy`` says to stop; return the report.

    The report counts what the engine used, in its own unit. A quota stop releases the tasks nobody has settled, so no
    attempt is consumed. Each claim takes ``band`` (every priority when it is ``None``).
    """
    tally, run = Tally(), EngineRun(deps.engine)
    finish = _drain(deps, policy, tally, run, PriorityBand() if band is None else band)
    tally.neurons_used, tally.tokens_used, tally.characters_used = run.neurons, run.tokens, run.characters
    return _report(deps, tally, finish)
