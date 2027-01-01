"""``items propose-private``: name the private candidates with the naming model, and write them as a TSV for the owner (D2, step 11)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import EXIT_USAGE, fail, handles_api_errors
from discovery_ingest.cli.items.commands import items_app
from discovery_ingest.items.chat import WorkersAiChatModel
from discovery_ingest.items.models import EntryRead
from discovery_ingest.items.settings import ItemNameSettings
from discovery_ingest.linking.entry_pages import entries_of, read_entry_pages
from discovery_ingest.linking.key_file import KeyFileExistsError, refuse_existing
from discovery_ingest.linking.propose import ProposeRequest, propose_private
from discovery_ingest.linking.propose_name import NamingPort


@dataclass(frozen=True, slots=True)
class ProposeSetup:
    """What one proposal reads: the entries, the approved version, the registry names, and the naming model."""

    entries: list[EntryRead]
    approved: str | None
    existing_names: frozenset[str]
    naming: NamingPort


@items_app.command("propose-private")
@handles_api_errors("items")
def items_propose_private(
    ctx: typer.Context,
    out: Annotated[Path, typer.Option("--out", help="The new TSV. An existing file is never overwritten.")],
    top: Annotated[int, typer.Option("--top", min=1, help="Texts with the highest service count to name.")] = 500,
) -> None:
    """Name the private candidates with the naming model, and write one TSV row per proposed name."""
    _refuse_existing(out)
    setup = build_propose_setup(ctx)
    report = propose_private(
        ProposeRequest(out=out, top=top, approved=setup.approved, existing_names=setup.existing_names),
        setup.entries,
        setup.naming,
    )
    typer.echo(report.model_dump_json())


def build_propose_setup(ctx: typer.Context) -> ProposeSetup:
    """Return the setup of one proposal, or exit 2 when the naming model has no credential; values are never printed."""
    settings = ItemNameSettings()
    missing = settings.missing_ai_credentials()
    if missing:
        fail(f"items propose-private needs these environment variables: {', '.join(missing)}", EXIT_USAGE)
    client = api_client(ctx)
    pages = read_entry_pages(client.items)
    existing = frozenset(item.name for item in client.items.registry().items)
    return ProposeSetup(
        entries=entries_of(pages),
        approved=pages[0].approved_linker_version,
        existing_names=existing,
        naming=WorkersAiChatModel(settings, settings.item_name_model),
    )


def _refuse_existing(out: Path) -> None:
    """Exit 2 when ``out`` exists, before any call is made."""
    try:
        refuse_existing(out)
    except KeyFileExistsError as err:
        fail(f"items propose-private refused: {err}", EXIT_USAGE)
