"""``translate drain``: the options of one translation drain, and the run that builds the engine and returns the report."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.schemas import DrainReport
from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.locale_codes import UnmappedLocaleError
from discovery_ingest.translation.registry import EngineConfig, UnknownEngineError, build_engine
from discovery_ingest.translation.settings import TranslationSettings
from discovery_ingest.translation_models import PriorityBand
from discovery_ingest.worker.llm_setup import EXIT_MISSING_SETTINGS, LlmSetupError
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.run import run_recorded
from discovery_ingest.worker.translate_drain import TranslateDeps, run_translate_drain

TRANSLATE_MIN_INTERVAL_SECONDS = 1.0
DEFAULT_TASKS_PER_BATCH = 10
DEFAULT_CONCURRENCY = 2
"""Engine calls in flight at once, when the engine allows it (``claude-code`` allows four; ``llm`` allows one)."""


@dataclass(frozen=True, slots=True)
class TranslateOptions:
    """The bounds of one translation drain as the operator gave them, the engine it runs on (``None``: ``TRANSLATION_ENGINE``) and its priority band."""

    max_tasks: int = DEFAULT_TASKS_PER_BATCH
    max_batches: int = 1
    time_budget_seconds: float | None = None
    concurrency: int = DEFAULT_CONCURRENCY
    engine: str | None = None
    band: PriorityBand = field(default_factory=PriorityBand)

    def policy(self) -> DrainPolicy:
        """Return the validated policy, or raise :class:`ValueError` naming the bound that is out of range."""
        return DrainPolicy(
            max_tasks=self.max_tasks,
            max_batches=self.max_batches,
            time_budget_seconds=self.time_budget_seconds,
            concurrency=self.concurrency,
        )


def build_translation_engine(
    settings: TranslationSettings, http: httpx.Client, min_interval_seconds: float
) -> TranslationEngine:
    """Build the engine ``settings`` names, paced by ``min_interval_seconds``; raise :class:`LlmSetupError` when it cannot start."""
    config = EngineConfig(model=settings.translation_model, http=http, min_interval_seconds=min_interval_seconds)
    try:
        return build_engine(settings.translation_engine, config)
    except (ValueError, UnknownEngineError, UnmappedLocaleError) as err:
        raise LlmSetupError(
            f"translation engine {settings.translation_engine!r} cannot start: {err}", EXIT_MISSING_SETTINGS
        ) from err


def _with_engine(settings: TranslationSettings, engine: str | None) -> TranslationSettings:
    """Return ``settings`` with ``engine`` in place of ``TRANSLATION_ENGINE`` when one was named; the name is checked by the caller."""
    return settings if engine is None else settings.model_copy(update={"translation_engine": engine})


def run_translate(
    options: TranslateOptions, settings: TranslationSettings, client: DiscoveryIngestClient
) -> DrainReport:
    """Build the engine the options or ``settings`` name, then run the drain as a ``translate`` run.

    The engine is built before the run opens: :class:`LlmSetupError` (it cannot start) propagates with its
    ``exit_code``. :class:`ValueError` names an out-of-range bound. The claims name that engine and take
    ``options.band``.
    """
    policy, chosen = options.policy(), _with_engine(settings, options.engine)
    with httpx.Client(trust_env=True) as http:
        engine = build_translation_engine(chosen, http, TRANSLATE_MIN_INTERVAL_SECONDS)
        deps = TranslateDeps(client, engine, glossary=chosen.translation_glossary_mode)
        return run_recorded(client, "translate", lambda: run_translate_drain(deps, policy, band=options.band))
