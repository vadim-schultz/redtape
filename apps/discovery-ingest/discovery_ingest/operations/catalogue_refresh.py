"""``catalogue refresh``: re-enqueue the stale portal pages of the weekly run, within the requested bound."""

from __future__ import annotations

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.operations.requeue import Counts, enqueue_counted
from discovery_ingest.schemas import StaleFetchRead, TaskEnqueueRequest


def refresh_bound(requested: int) -> int:
    """Return how many stale pages one weekly run may refresh: the request, never below zero."""
    return max(0, requested)


def refresh_stale_fetches(client: DiscoveryIngestClient, *, max_rows: int) -> Counts:
    """Enqueue a fetch_url under the week's key for up to the bound of stale pages; a bound of zero makes no request.

    A refused listing raises the API error. A refused enqueue is counted as failed and the run goes on.
    """
    bound = refresh_bound(max_rows)
    counts = Counts()
    if bound == 0:
        return counts
    page = client.catalogue.stale_fetches(limit=bound)
    counts.pages = len(page.items)
    for row in page.items:
        enqueue_counted(client, _refresh_request(row, page.input_key), counts)
    return counts


def _refresh_request(row: StaleFetchRead, input_key: str) -> TaskEnqueueRequest:
    """Return the fetch_url enqueue for one stale page, keyed by the week so a repeat in the same week is a no-op."""
    return TaskEnqueueRequest(
        catalogue_service_id=row.catalogue_service_id,
        kind="fetch_url",
        target_url=row.target_url,
        input_key=input_key,
    )
