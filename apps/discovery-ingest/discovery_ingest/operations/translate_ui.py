"""``i18n translate-ui``: build the engine, translate one locale, record it in the manifest."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import httpx

from discovery_ingest.client import DiscoveryIngestClient, DiscoveryMachineApiError
from discovery_ingest.extract.llm.taxonomy import Taxonomy
from discovery_ingest.i18n.files import Layout, TranslationFiles
from discovery_ingest.i18n.locales import allow_unchanged
from discovery_ingest.i18n.machine_text import MachineTextTranslator
from discovery_ingest.i18n.manifest import load_manifest, record_generation, save_manifest
from discovery_ingest.i18n.sources import read_sources
from discovery_ingest.i18n.translate_ui import BATCH_SIZE, UiJob, UiReport, translate_locale
from discovery_ingest.operations.translate_drain import build_translation_engine
from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.engine_run import EngineRun
from discovery_ingest.translation.glossary import load_glossary
from discovery_ingest.translation.repair import Translator
from discovery_ingest.translation.settings import TranslationSettings
from discovery_ingest.worker.llm_setup import EXIT_NOT_READY, LlmSetupError

UI_MIN_INTERVAL_SECONDS = 1.0
MANIFEST_FILE = "review.json"


@dataclass(frozen=True, slots=True)
class TranslateUiRequest:
    """What the operator asked for: a locale, the checkout to read and write and the batch size."""

    locale: str
    repo_root: Path
    batch_size: int = BATCH_SIZE


@dataclass(frozen=True, slots=True)
class UiOutcome:
    """The report of the run and what it used: neurons or characters, in the engine's unit."""

    report: UiReport
    neurons: float
    characters_used: int = 0

    def as_json(self) -> dict[str, object]:
        """Return the report and the spend as one JSON-ready mapping."""
        return {**asdict(self.report), "neurons": self.neurons, "characters_used": self.characters_used}


def _translator_for(engine: TranslationEngine, run: EngineRun) -> Translator:
    """Return the run's translator; a character-billed engine is machine translation."""
    return MachineTextTranslator(run) if engine.usage_unit == "characters" else run


def _record(layout: Layout, report: UiReport) -> None:
    """Record the run in the manifest when it generated anything: the locale is machine text until reviewed."""
    if not report.translated:
        return
    path = layout.seed_dir / MANIFEST_FILE
    save_manifest(
        path, record_generation(load_manifest(path), report.locale, model=report.model, generated=report.translated)
    )


def _taxonomy(client: DiscoveryIngestClient) -> Taxonomy:
    try:
        return client.candidates.taxonomy()
    except DiscoveryMachineApiError as err:
        raise LlmSetupError(f"cannot read the taxonomy (GET /machine/taxonomy): {err}", EXIT_NOT_READY) from err


def _job(request: TranslateUiRequest, layout: Layout, client: DiscoveryIngestClient) -> UiJob:
    sources = tuple(read_sources(layout, _taxonomy(client)))
    glossary, allow = load_glossary(request.locale), allow_unchanged(request.locale)
    return UiJob(request.locale, sources, glossary, allow, request.batch_size)


def run_translate_ui(
    request: TranslateUiRequest, settings: TranslationSettings, client: DiscoveryIngestClient
) -> UiOutcome:
    """Translate ``request.locale`` through the engine ``settings`` names and report what it used.

    :class:`~discovery_ingest.worker.llm_setup.LlmSetupError` propagates when the engine cannot start or the taxonomy
    cannot be read.
    """
    layout = Layout.under(request.repo_root)
    job = _job(request, layout, client)
    with httpx.Client(trust_env=True) as http:
        engine = build_translation_engine(settings, http, UI_MIN_INTERVAL_SECONDS)
        run = EngineRun(engine)
        report = translate_locale(job, _translator_for(engine, run), TranslationFiles(layout))
    _record(layout, report)
    return UiOutcome(report, run.neurons, run.characters)
