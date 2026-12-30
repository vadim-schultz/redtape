"""``pvog``: the PVOG Suchdienst catalogue ingest."""

from typing import Annotated
from uuid import UUID

import typer

from discovery_ingest.catalogue_scope import FEDERAL_ARS
from discovery_ingest.cli.context import api_client, settings_of
from discovery_ingest.cli.errors import EXIT_USAGE, HELP_OPTIONS, fail, handles_api_errors, show_help_without_subcommand
from discovery_ingest.cli.pvog.crawls import run_crawl
from discovery_ingest.cli.pvog.selection import CrawlSelection, SelectionError, select_targets
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.config import IngestSettings
from discovery_ingest.operations.pvog_source import PvogSourceSettings
from discovery_ingest.pvog.category_mapping import CrosswalkError
from discovery_ingest.pvog.client import PvogClient
from discovery_ingest.pvog.errors import PvogClientError
from discovery_ingest.pvog.targets import RowTarget
from discovery_ingest.pvog.transport import Pacing

pvog_app = typer.Typer(
    name="pvog",
    help="PVOG Suchdienst catalogue ingest",
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
    context_settings=HELP_OPTIONS,
)


@pvog_app.callback(invoke_without_command=True)
def pvog_group(ctx: typer.Context) -> None:
    """PVOG Suchdienst catalogue ingest."""
    show_help_without_subcommand(ctx)


def _pacing(settings: IngestSettings) -> Pacing:
    """Return the request spacing of the settings, for every PVOG client of the run."""
    return Pacing(interval_seconds=settings.pvog_request_interval_seconds)


@pvog_app.command("run")
@handles_api_errors("pvog")
def pvog_run(
    ctx: typer.Context,
    jurisdiction_id: Annotated[
        UUID | None,
        typer.Option("--jurisdiction-id", help="Jurisdiction UUID for federal scope (ars 000000000000)"),
    ] = None,
    land: Annotated[
        str | None,
        typer.Option("--land", help="One state by its abbreviation, for example BY (ars of that state)"),
    ] = None,
    state_ids: Annotated[
        str | None,
        typer.Option(
            "--state-ids", envvar="STATE_JURISDICTION_IDS", help="JSON object from state code to jurisdiction id"
        ),
    ] = None,
    max_pages: Annotated[
        int | None, typer.Option("--max-pages", help="Optional cap on PVOG pagination pages per run")
    ] = None,
) -> None:
    """Upsert rows from PVOG Suchdienst API."""
    try:
        targets = select_targets(CrawlSelection(land, jurisdiction_id, state_ids))
    except SelectionError as err:
        fail(str(err), EXIT_USAGE)
    settings = settings_of(ctx)
    client = api_client(ctx)
    try:
        crosswalk = client.candidates.crosswalk()
    except CrosswalkError as err:
        fail(str(err))
    failures = [
        message
        for target in targets
        if (message := _crawl(target, settings, client, max_pages, crosswalk.artifact_version)) is not None
    ]
    if failures:
        fail(failures[-1])


def _crawl(
    target: RowTarget,
    settings: IngestSettings,
    client: DiscoveryIngestClient,
    max_pages: int | None,
    mapping_version: str,
) -> str | None:
    """Run one crawl of ``target`` with the run's client, pacing and bounds, and return its failure message."""
    return run_crawl(
        target,
        walk=PvogClient(settings.pvog_api_base_url, pacing=_pacing(settings)),
        settings=PvogSourceSettings(max_pages=max_pages, mapping_version=mapping_version),
        client=client,
    )


@pvog_app.command("vocabulary")
def pvog_vocabulary(ctx: typer.Context) -> None:
    """Print the full personalMatters leaf vocabulary from the v7 bootstrap tree."""
    settings = settings_of(ctx)
    pvog = PvogClient(settings.pvog_api_base_url, pacing=_pacing(settings))
    try:
        codes = pvog.fetch_personal_matter_vocabulary(ars=FEDERAL_ARS)
    except PvogClientError as err:
        fail(str(err))
    typer.echo("\n".join(codes))
