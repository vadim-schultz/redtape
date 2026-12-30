"""``items link``: decide the due entries with the approved linker version, store them, and print one JSON report (D2, step 9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import typer

from discovery_ingest.cli.context import api_client
from discovery_ingest.cli.errors import EXIT_FAILED, fail, handles_api_errors
from discovery_ingest.cli.items.commands import items_app
from discovery_ingest.cli.items.wiring import link_models, link_settings, registry_documents
from discovery_ingest.extract.llm.start_pacer import StartPacer
from discovery_ingest.items.models import EntryRead
from discovery_ingest.linking.chat import CloudflareChat
from discovery_ingest.linking.embedding import link_text_embedder
from discovery_ingest.linking.entry_pages import entries_of, read_entry_pages
from discovery_ingest.linking.link_run import LinkPorts, approval_outcome, run_link
from discovery_ingest.linking.ports import EntriesSource
from discovery_ingest.linking.retrieval import Retriever
from discovery_ingest.linking.settings import LINK_START_INTERVAL_SECONDS
from discovery_ingest.linking.version import current_inputs, linker_version

COMPLETE_STOPS = ("completed", "max entries reached")
"""Stop reasons that end a run without an error; any other reason exits 1."""


@dataclass(frozen=True, slots=True)
class LinkSetup:
    """What one ``items link`` run reads and writes: the entry list, the ports of the run, and the configured workers."""

    items: EntriesSource
    ports: LinkPorts
    concurrency: int


@dataclass(frozen=True, slots=True)
class _Limits:
    """The limits of one run: the cap on due entries, and the number of decisions in flight."""

    max_entries: int | None
    concurrency: int


@items_app.command("link")
@handles_api_errors("items")
def items_link(
    ctx: typer.Context,
    max_entries: Annotated[
        int | None,
        typer.Option("--max-entries", min=1, help="Decide at most this many due entries (default: all of them)."),
    ] = None,
    concurrency: Annotated[
        int | None,
        typer.Option("--concurrency", min=1, help="Decisions in flight at once (default: LINK_CONCURRENCY)."),
    ] = None,
) -> None:
    """Decide the due entries with the approved linker version and print one JSON report; exit 1 on an error stop."""
    setup = build_link_setup(ctx)
    pages = read_entry_pages(setup.items)
    approved = pages[0].approved_linker_version
    limits = _Limits(max_entries, setup.concurrency if concurrency is None else concurrency)
    match approval_outcome(approved, setup.ports.linker_version):
        case "unset":
            _skip_without_approval()
        case "differs":
            _refuse_other_version(approved, setup.ports.linker_version)
        case "approved":
            _run_and_report(entries_of(pages), setup.ports, limits)


def _skip_without_approval() -> None:
    """Say that nothing is approved, so nothing is decided; the command exits 0."""
    typer.echo("skipped: no approved linker version")


def _refuse_other_version(approved: str | None, current: str) -> None:
    """Exit 1 before any model call: the approved version is another one than this code."""
    fail(f"items link refused: the approved linker version {approved} is not {current}", EXIT_FAILED)


def _run_and_report(entries: list[EntryRead], ports: LinkPorts, limits: _Limits) -> None:
    """Run the loop over ``entries``, print its report, and exit 1 when it stopped on an error."""
    report = run_link(entries, ports, max_entries=limits.max_entries, concurrency=limits.concurrency)
    typer.echo(report.model_dump_json())
    if report.stop_reason not in COMPLETE_STOPS:
        raise typer.Exit(EXIT_FAILED)


def build_link_setup(ctx: typer.Context) -> LinkSetup:
    """Return the setup of a run: one chat client that shares one start pacer between its threads, and the linker version."""
    settings = link_settings()
    client = api_client(ctx)
    documents = registry_documents(client)
    chat = CloudflareChat(settings, throttle=StartPacer(LINK_START_INTERVAL_SECONDS))
    ports = LinkPorts(
        sink=client.items,
        candidates=Retriever(link_text_embedder(settings), documents),
        models=link_models(settings, chat),
        linker_version=linker_version(current_inputs(settings)),
    )
    return LinkSetup(items=client.items, ports=ports, concurrency=settings.link_concurrency)
