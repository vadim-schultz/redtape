"""``pvog``: the PVOG Suchdienst catalogue ingest."""

from typing import Annotated
from uuid import UUID

import typer

from discovery_ingest.catalogue_scope import FEDERAL_ARS
from discovery_ingest.cli.context import api_client, settings_of
from discovery_ingest.cli.errors import (
    EXIT_FAILED,
    EXIT_USAGE,
    HELP_OPTIONS,
    fail,
    handles_api_errors,
    show_help_without_subcommand,
)
from discovery_ingest.cli.pvog.crawls import CrawlRun, run_crawl
from discovery_ingest.cli.pvog.selection import CrawlSelection, SelectionError, select_targets
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.config import IngestSettings
from discovery_ingest.operations.pvog_source import PvogSourceSettings
from discovery_ingest.pvog.category_mapping import CrosswalkError, MachineCrosswalk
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
    targets = _targets_or_fail(CrawlSelection(land, jurisdiction_id, state_ids))
    settings = settings_of(ctx)
    client = api_client(ctx)
    crosswalk = _crosswalk_or_fail(client)
    run = CrawlRun(
        walk=PvogClient(settings.pvog_api_base_url, pacing=_pacing(settings)),
        client=client,
        settings=PvogSourceSettings(max_pages=max_pages, mapping_version=crosswalk.artifact_version),
    )
    outcomes = [run_crawl(target, run) for target in targets]
    if not all(outcomes):
        raise typer.Exit(EXIT_FAILED)


def _targets_or_fail(selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return the targets that the options select, or exit 2 with the reason when they select none."""
    try:
        return select_targets(selection)
    except SelectionError as err:
        fail(str(err), EXIT_USAGE)


def _crosswalk_or_fail(client: DiscoveryIngestClient) -> MachineCrosswalk:
    """Return the PVOG crosswalk of the discovery API, or exit 1 with the reason when it has none."""
    try:
        return client.candidates.crosswalk()
    except CrosswalkError as err:
        fail(str(err))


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
