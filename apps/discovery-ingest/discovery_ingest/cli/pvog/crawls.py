"""One PVOG crawl of one scope: run it, print its report line, and return its failure message when it failed."""

from __future__ import annotations

import typer

from discovery_ingest.cli.render import echo_skip
from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.operations.catalogue import NothingToIngest, ingest
from discovery_ingest.operations.pvog_source import PvogRecordWalk, PvogSource, PvogSourceSettings
from discovery_ingest.operations.results import IngestResult
from discovery_ingest.pvog.errors import PvogClientError
from discovery_ingest.pvog.meter import CrawlMeter
from discovery_ingest.pvog.targets import RowTarget


def run_crawl(
    target: RowTarget,
    *,
    walk: PvogRecordWalk,
    settings: PvogSourceSettings,
    client: DiscoveryIngestClient,
) -> str | None:
    """Run one crawl of ``target``, print its report line, and return the failure message, or ``None`` when it posted."""
    source = PvogSource(walk, target, settings)
    try:
        result = ingest(source, client, on_skip=echo_skip)
    except (PvogClientError, NothingToIngest) as err:
        typer.echo(report_line(target.label, source.meter, None))
        return str(err)
    typer.echo(report_line(target.label, source.meter, result))
    return None


def report_line(label: str, meter: CrawlMeter, result: IngestResult | None) -> str:
    """Return the report line of one crawl: its scope, its status, its pages and rows, and whether the cap cut it."""
    fields = [
        f"scope={label}",
        "status=failed" if result is None else "status=ok",
        f"pages_fetched={meter.pages_fetched}",
    ]
    if result is not None:
        fields += [f"rows_posted={result.rows_posted}", f"rows_skipped={result.rows_skipped}"]
    fields.append(f"truncated={str(meter.truncated).lower()}")
    return "pvog run: " + " ".join(fields)
