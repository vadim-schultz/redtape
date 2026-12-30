"""One PVOG crawl of one scope: run it, print its report line, and echo its failure on stderr when it failed."""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True, slots=True)
class CrawlRun:
    """What the crawls of one ``pvog run`` share: the PVOG walk, the discovery API client and the source settings."""

    walk: PvogRecordWalk
    client: DiscoveryIngestClient
    settings: PvogSourceSettings


def run_crawl(target: RowTarget, run: CrawlRun) -> bool:
    """Run one crawl of ``target`` and print its report line; return ``True`` when it posted, else ``False``."""
    source = PvogSource(run.walk, target, run.settings)
    try:
        result = ingest(source, run.client, on_skip=echo_skip)
    except CRAWL_FAILURES as err:
        typer.echo(failed_report_line(target.label, source.meter))
        typer.echo(failure_message(err), err=True)
        return False
    typer.echo(posted_report_line(target.label, source.meter, result))
    return True


def failure_message(err: Exception) -> str:
    """Return the stderr message of a failed crawl; an API refusal keeps the ``pvog command failed`` prefix."""
    if isinstance(err, DiscoveryMachineApiError):
        return f"pvog command failed: {err}"
    return str(err)


def failed_report_line(label: str, meter: CrawlMeter) -> str:
    """Return the report line of a crawl that failed before it posted its rows."""
    return _report_line(label, "failed", meter, ())


def posted_report_line(label: str, meter: CrawlMeter, result: IngestResult) -> str:
    """Return the report line of a crawl that posted: its pages, then its rows posted and skipped."""
    rows = (f"rows_posted={result.rows_posted}", f"rows_skipped={result.rows_skipped}")
    return _report_line(label, "ok", meter, rows)


def _report_line(label: str, status: str, meter: CrawlMeter, rows: tuple[str, ...]) -> str:
    """Join the fields of one report line: scope, status, pages, the row counts and the truncation."""
    truncated = f"truncated={str(meter.truncated).lower()}"
    fields = (f"scope={label}", f"status={status}", f"pages_fetched={meter.pages_fetched}", *rows, truncated)
    return "pvog run: " + " ".join(fields)
