"""``items``: the item registry, named from the service keys by the naming model."""

from __future__ import annotations

from typing import Annotated

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import (
    EXIT_FAILED,
    HELP_OPTIONS,
    fail,
    handles_api_errors,
    show_help_without_subcommand,
)
from discovery_ingest.items.chat import WorkersAiChatModel
from discovery_ingest.items.naming import RunStopped, name_items
from discovery_ingest.items.settings import ItemNameSettings

EXIT_MISSING_SETTINGS = 2
"""Exit code when the naming run has no Workers AI credential."""

items_app = typer.Typer(
    name="items",
    help="Item registry: name the undecided service keys with the naming model.",
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
    context_settings=HELP_OPTIONS,
)


@items_app.callback(invoke_without_command=True)
def items_group(ctx: typer.Context) -> None:
    """Item registry: name the undecided service keys with the naming model."""
    show_help_without_subcommand(ctx)


@items_app.command("name")
@handles_api_errors("items")
def items_name(
    ctx: typer.Context,
    max_keys: Annotated[
        int | None,
        typer.Option("--max-keys", min=1, help="Read at most this many undecided keys (default: all of them)."),
    ] = None,
) -> None:
    """Name the undecided keys that carry an action code, and print the run's counts as JSON."""
    settings = ItemNameSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items name needs these environment variables: {', '.join(missing)}", EXIT_MISSING_SETTINGS)
    try:
        report = name_items(
            api_client(ctx).items, WorkersAiChatModel(settings, settings.item_name_model), max_keys=max_keys
        )
    except RunStopped as stopped:
        typer.echo(stopped.report.model_dump_json())
        fail(f"items name stopped: {stopped.reason}", EXIT_FAILED)
    typer.echo(report.model_dump_json())
    if report.batches_failed:
        raise typer.Exit(EXIT_FAILED)
