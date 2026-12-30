"""``translate probe``: cost an engine on a fixed sample of real candidates; nothing is stored."""

from pathlib import Path
from typing import Annotated

import typer

from discovery_ingest.cli.errors import EXIT_FAILED, EXIT_USAGE, fail
from discovery_ingest.cli.translate.app import translate_app
from discovery_ingest.operations.probes import ProbeOutcome
from discovery_ingest.operations.translate_probe import TranslateProbeRequest, translate_probe
from discovery_ingest.translation.locale_codes import UnmappedLocaleError, require_coverage
from discovery_ingest.translation.registry import UnknownEngineError, require_registered
from discovery_ingest.translation.settings import ProbeSourceSettings, load_translation_settings

DEFAULT_SAMPLE = 50
DEFAULT_DAILY_BUDGET = 9500.0


def _engine_for(engine: str | None) -> str:
    """Return the engine to probe (the option, else ``TRANSLATION_ENGINE``) once it is registered, or exit 2."""
    chosen = engine or load_translation_settings().translation_engine
    try:
        require_registered(chosen)
    except UnknownEngineError as err:
        fail(str(err), EXIT_USAGE)
    return chosen


def _locale(engine: str, locale: str | None) -> str:
    """Return the locale to probe; exit 2 when it is missing or the engine has no code for it."""
    if locale is None:
        fail("--locale is required", EXIT_USAGE)
    try:
        require_coverage(engine, (locale,))
    except UnmappedLocaleError as err:
        fail(str(err), EXIT_USAGE)
    return locale


def _positive(name: str, value: float) -> None:
    if value < 1:
        fail(f"{name} must be at least 1", EXIT_USAGE)


def _candidate_probe(request: TranslateProbeRequest) -> ProbeOutcome:
    """Probe a sample of the public candidates; the list is read first, and nothing is stored."""
    source = ProbeSourceSettings()
    if source.missing():
        fail(f"missing environment: {', '.join(source.missing())}", EXIT_USAGE)
    try:
        return translate_probe(request, source.discovery_api_url or "")
    except ValueError as err:
        fail(str(err), EXIT_USAGE)


@translate_app.command("probe")
def translate_probe_command(
    locale: Annotated[str | None, typer.Option("--locale", help="Target locale code, for example tr")] = None,
    sample: Annotated[int, typer.Option("--sample", help="Real candidates to translate")] = DEFAULT_SAMPLE,
    engine: Annotated[
        str | None, typer.Option("--engine", help="A registered engine (default TRANSLATION_ENGINE)")
    ] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model override for the engine")] = None,
    sheet: Annotated[
        Path | None,
        typer.Option("--sheet", help="Spot-check sheet (CSV); default translation-probe/<engine>-<locale>.csv"),
    ] = None,
    daily_budget: Annotated[
        float, typer.Option("--daily-budget", help="Neurons a day for translation, for the days projection")
    ] = DEFAULT_DAILY_BUDGET,
) -> None:
    """Probe an engine on a sample of real candidates and print one JSON report (nothing is stored)."""
    for name, value in (("--sample", sample), ("--daily-budget", daily_budget)):
        _positive(name, value)
    chosen = _engine_for(engine)
    request = TranslateProbeRequest(chosen, _locale(chosen, locale), sample, model, sheet, daily_budget)
    outcome = _candidate_probe(request)
    typer.echo("\n".join(outcome.lines))
    if outcome.failed:
        raise typer.Exit(EXIT_FAILED)
