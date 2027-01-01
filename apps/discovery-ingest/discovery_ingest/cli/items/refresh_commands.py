"""``items refresh``: refresh every page of registry items and print the run's totals as JSON (D4b, step 2)."""

from __future__ import annotations

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import handles_api_errors
from discovery_ingest.cli.items.commands import items_app
from discovery_ingest.items.refresh import run_refresh


@items_app.command("refresh")
@handles_api_errors("items")
def items_refresh(ctx: typer.Context) -> None:
    """Refresh every registry item, page by page, and print the run's totals as JSON."""
    typer.echo(run_refresh(api_client(ctx).items).model_dump_json())
