"""PVOG Suchdienst client: the Lebenslagen tree walk, the paginated search and the row mapping."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypeVar
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel

from discovery_ingest.catalogue_scope import FEDERAL_ARS
from discovery_ingest.pvog.meter import CrawlMeter
from discovery_ingest.pvog.models import PvogBootstrap, PvogPage, PvogRecord, PvogSourcePath
from discovery_ingest.pvog.transport import Pacing, PvogTransport

BOOTSTRAP_PERSONAL_MATTER = "Geburt"
V7_PAGE_SIZE = 100
M = TypeVar("M", bound=BaseModel)


class PvogClient:
    """Fetch paginated Leistungen / servicedescription pages from PVOG Suchdienst."""

    def __init__(
        self,
        base_url: str,
        *,
        http_client: httpx.Client | None = None,
        pacing: Pacing | None = None,
    ) -> None:
        """Keep the base URL and the transport; without a pacing the client pauses one second between requests."""
        self._base_url = base_url.rstrip("/")
        self._transport = PvogTransport(http_client=http_client, pacing=Pacing() if pacing is None else pacing)

    def iter_records(
        self,
        *,
        ars: str = FEDERAL_ARS,
        meter: CrawlMeter | None = None,
    ) -> Iterator[tuple[str, PvogRecord]]:
        """Yield ``(personal_matter_code, record)`` from the v7 Lebenslagen tree walk and paginated search.

        ``meter`` counts every GET, the bootstrap page included, and stops the walk at its page cap.
        """
        crawl = CrawlMeter() if meter is None else meter
        bootstrap = self._fetch_bootstrap(ars, crawl)
        if bootstrap is None:
            return
        yield from self._collect_rows(ars, bootstrap, crawl).values()

    def _collect_rows(self, ars: str, bootstrap: PvogBootstrap, meter: CrawlMeter) -> dict[str, tuple[str, PvogRecord]]:
        """Walk every leaf code and keep each row once, under its first code, with the path of every code it was under."""
        paths = bootstrap.leaf_paths()
        rows: dict[str, tuple[str, PvogRecord]] = {}
        for code in bootstrap.leaf_codes():
            for record in self._leaf_records(ars, code, meter):
                _keep_row(rows, code, record, paths)
        return rows

    def fetch_personal_matter_vocabulary(self, *, ars: str = FEDERAL_ARS) -> list[str]:
        """Fetch the v7 facades bootstrap page and return its full leaf personalMatters vocabulary.

        Sorted ascending string order, deduplicated.
        """
        return self._fetch_page(_bootstrap_url(self._base_url, ars), PvogBootstrap).leaf_codes()

    def _fetch_bootstrap(self, ars: str, meter: CrawlMeter) -> PvogBootstrap | None:
        """Fetch the facades bootstrap page, or return ``None`` when the page cap refuses it."""
        if not meter.may_fetch():
            return None
        bootstrap = self._fetch_page(_bootstrap_url(self._base_url, ars), PvogBootstrap)
        meter.record_page()
        return bootstrap

    def _leaf_records(self, ars: str, code: str, meter: CrawlMeter) -> Iterator[PvogRecord]:
        """Yield the rows of every search page of one Lebenslage code, until the last page or the page cap."""
        page_index = 0
        while meter.may_fetch():
            url = _build_v7_url(self._base_url, ars, V7Query(code, facades=False, page=page_index))
            page = self._fetch_page(url, PvogPage)
            meter.record_page()
            records, is_last = page.records_and_last
            yield from records
            if is_last or not records:
                return
            page_index += 1

    def _fetch_page(self, url: str, model: type[M]) -> M:
        """GET ``url`` and validate its JSON object as ``model``."""
        return model.model_validate(self._transport.get_json(url))


def _keep_row(
    rows: dict[str, tuple[str, PvogRecord]], code: str, record: PvogRecord, paths: dict[str, PvogSourcePath]
) -> None:
    """Keep the first record of each id in ``rows`` and attach the path of ``code`` to the kept record."""
    lb_id = record.dedupe_id
    if lb_id is None:
        return
    _, kept = rows.setdefault(lb_id, (code, record))
    path = paths.get(code)
    if path is not None:
        kept.attach_source_path(path)


@dataclass(frozen=True, slots=True)
class V7Query:
    """The query of one v7 search: its personal matter, whether facades are asked, and its page when paging."""

    personal_matter: str
    facades: bool
    page: int | None = None


def _bootstrap_url(base_url: str, ars: str) -> str:
    """Return the facades bootstrap URL of the Lebenslagen tree for ``ars``."""
    return _build_v7_url(base_url, ars, V7Query(BOOTSTRAP_PERSONAL_MATTER, facades=True))


def _build_v7_url(base_url: str, ars: str, query: V7Query) -> str:
    """Build a v7 servicedescriptions search URL with stable query parameter order."""
    params: list[tuple[str, str]] = [
        ("personalMatters", query.personal_matter),
        ("facades", "true" if query.facades else "false"),
        ("size", str(V7_PAGE_SIZE)),
    ]
    if query.page is not None:
        params.append(("page", str(query.page)))
    return f"{base_url.rstrip('/')}/v7/servicedescriptions/{ars}?{urlencode(params)}"
