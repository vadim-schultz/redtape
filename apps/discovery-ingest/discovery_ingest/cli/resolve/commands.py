"""``resolve``: ``drain`` leases resolution packets and posts their verdicts; ``summary`` counts the queue."""

from __future__ import annotations

import json
from typing import Annotated

import typer

from discovery_ingest.cli.errors import (
    EXIT_FAILED,
    EXIT_USAGE,
    HELP_OPTIONS,
    fail,
    handles_api_errors,
    show_help_without_subcommand,
)
from discovery_ingest.config import IngestSettings, load_ingest_settings
from discovery_ingest.resolution.machine import ResolutionMachine
from discovery_ingest.resolution.run import DEFAULT_NEURON_BUDGET, ResolveEnv, ResolveOptions, run_resolve
from discovery_ingest.resolution.settings import load_resolve_settings
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.llm_setup import LlmSetupError

EXIT_NOTHING_READY = 3

resolve_app = typer.Typer(
    name="resolve",
    help="Document resolution: drain the packets of the ambiguous band",
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
    context_settings=HELP_OPTIONS,
)


@resolve_app.callback(invoke_without_command=True)
def resolve_group(ctx: typer.Context) -> None:
    """Document resolution."""
    show_help_without_subcommand(ctx)


@resolve_app.command("drain")
def resolve_drain(
    max_tasks: Annotated[int, typer.Option("--max-tasks", help="Packets per claim request (1-50, default 20)")] = 20,
    max_batches: Annotated[int, typer.Option("--max-batches", help="Maximum claim batches (positive, default 1)")] = 1,
    time_budget_seconds: Annotated[
        float | None,
        typer.Option("--time-budget-seconds", help="Optional positive wall-clock budget for the whole drain"),
    ] = None,
    neuron_budget: Annotated[
        float,
        typer.Option(
            "--neuron-budget",
            help="Workers AI neurons this run may spend (positive, default 1000; unused with no model)",
        ),
    ] = DEFAULT_NEURON_BUDGET,
) -> None:
    """Lease packets and post their verdicts; with RESOLVE_LLM_MODEL unset every packet gets abstain."""
    options = ResolveOptions(max_tasks, max_batches, time_budget_seconds, neuron_budget)
    try:
        options.policy()
    except ValueError as err:
        fail(f"invalid drain bounds: {err}", EXIT_USAGE)
    try:
        report = _run(options)
    except LlmSetupError as err:
        fail(str(err), err.exit_code)
    typer.echo(json.dumps(report.model_dump(mode="json")))
    if not report.succeeded:
        raise typer.Exit(EXIT_FAILED)


@resolve_app.command("summary")
@handles_api_errors("resolve")
def resolve_summary(
    require_pending: Annotated[
        bool,
        typer.Option("--require-pending", help="Exit 3 when no packet is ready (the workflow skips the drain)"),
    ] = False,
) -> None:
    """Print the resolution queue counts; exit 3 when ``--require-pending`` finds nothing ready."""
    settings = load_ingest_settings()
    with ResolutionMachine.from_settings(settings) as machine:
        summary = machine.resolution.summary()
    typer.echo(json.dumps(summary.model_dump(mode="json")))
    if require_pending and summary.ready == 0:
        typer.echo("nothing to resolve: no packet is ready", err=True)
        raise typer.Exit(EXIT_NOTHING_READY)


def _run(options: ResolveOptions) -> DrainReport:
    """Run one drain on the ingest settings and the model the environment names."""
    settings: IngestSettings = load_ingest_settings()
    with ResolutionMachine.from_settings(settings) as machine:
        return run_resolve(options, ResolveEnv(machine, settings, load_resolve_settings().model))
