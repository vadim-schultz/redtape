"""``items describe``: write the German description of each registry item that is due (D3a, step 4)."""

from __future__ import annotations

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import EXIT_FAILED, fail, handles_api_errors
from discovery_ingest.cli.items.commands import EXIT_MISSING_SETTINGS, items_app
from discovery_ingest.items.chat import WorkersAiChatModel
from discovery_ingest.items.describe import Describer, DescribeStopped
from discovery_ingest.items.settings import ItemDescribeSettings


@items_app.command("describe")
@handles_api_errors("items")
def items_describe(ctx: typer.Context) -> None:
    """Describe the registry items whose description is due, and print the run's counts as JSON."""
    settings = ItemDescribeSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items describe needs these environment variables: {', '.join(missing)}", EXIT_MISSING_SETTINGS)
    model = WorkersAiChatModel(settings, settings.item_describe_model)
    try:
        report = Describer(api_client(ctx).items, model, model_name=settings.item_describe_model).run()
    except DescribeStopped as stopped:
        typer.echo(stopped.report.model_dump_json())
        fail(f"items describe stopped: {stopped.reason}", EXIT_FAILED)
    typer.echo(report.model_dump_json())
    if report.failed:
        raise typer.Exit(EXIT_FAILED)
