"""One PVOG crawl of one scope: run it, print its report line, and echo its failure on stderr when it failed."""

from __future__ import annotations

import httpx
import typer

from discovery_ingest.cli.render import echo_skip
from discovery_ingest.client import DiscoveryIngestClient, DiscoveryMachineApiError
from discovery_ingest.operations.catalogue import NothingToIngest, ingest
from discovery_ingest.operations.pvog_source import PvogRecordWalk, PvogSource, PvogSourceSettings
from discovery_ingest.operations.results import IngestResult
from discovery_ingest.pvog.errors import PvogClientError
from discovery_ingest.pvog.meter import CrawlMeter
from discovery_ingest.pvog.targets import RowTarget

CRAWL_FAILURES = (PvogClientError, NothingToIngest, DiscoveryMachineApiError, httpx.TransportError)
"""The failures that end one crawl and let the run go on with the next scope."""


def run_crawl(
    target: RowTarget,
    *,
    walk: PvogRecordWalk,
    settings: PvogSourceSettings,
    client: DiscoveryIngestClient,
) -> bool:
    """Run one crawl of ``target`` and print its report line; return ``True`` when it posted, ``False`` when it failed."""
    source = PvogSource(walk, target, settings)
    try:
        result = ingest(source, client, on_skip=echo_skip)
    except CRAWL_FAILURES as err:
        typer.echo(report_line(target.label, source.meter, None))
        typer.echo(failure_message(err), err=True)
        return False
    typer.echo(report_line(target.label, source.meter, result))
    return True


def failure_message(err: Exception) -> str:
    """Return the stderr message of a failed crawl; a refusal of the discovery API keeps the ``pvog command failed`` prefix."""
    if isinstance(err, DiscoveryMachineApiError):
        return f"pvog command failed: {err}"
    return str(err)


def report_line(label: str, meter: CrawlMeter, result: IngestResult | None) -> str:
    """Return the report line of one crawl: its scope, its status, its pages and rows, and whether the cap cut it."""
    fields = [f"scope={label}", "status=failed" if result is None else "status=ok"]
    fields.append(f"pages_fetched={meter.pages_fetched}")
    if result is not None:
        fields += [f"rows_posted={result.rows_posted}", f"rows_skipped={result.rows_skipped}"]
    fields.append(f"truncated={str(meter.truncated).lower()}")
    return "pvog run: " + " ".join(fields)
