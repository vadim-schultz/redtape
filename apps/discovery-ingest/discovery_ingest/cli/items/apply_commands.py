"""``items apply-private``: post the rows that the owner marked yes as document items; nothing is linked (D2, step 12)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import EXIT_USAGE, fail, handles_api_errors
from discovery_ingest.cli.items.commands import items_app
from discovery_ingest.linking.apply_private import RegistryWriter, apply_private
from discovery_ingest.linking.apply_read import ProposalError


@items_app.command("apply-private")
@handles_api_errors("items")
def items_apply_private(
    ctx: typer.Context,
    proposals: Annotated[Path, typer.Option("--file", help="The reviewed TSV: yes rows become document items.")],
) -> None:
    """Post the rows marked yes as document items, print the counts and the refused names, and link nothing."""
    writer = build_registry_writer(ctx)
    try:
        report = apply_private(proposals, writer)
    except ProposalError as err:
        fail(f"items apply-private refused the file, nothing was written: {err}", EXIT_USAGE)
    typer.echo(report.model_dump_json())


def build_registry_writer(ctx: typer.Context) -> RegistryWriter:
    """Return the items client of this invocation, which puts the registry."""
    return api_client(ctx).items
