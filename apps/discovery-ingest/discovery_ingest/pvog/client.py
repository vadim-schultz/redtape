"""PVOG Suchdienst client: the Lebenslagen tree walk, the paginated search and the row mapping."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypeVar
from urllib.parse import urlencode
from uuid import UUID

import httpx
from pydantic import BaseModel

from discovery_ingest.catalogue_scope import FEDERAL_ARS
from discovery_ingest.page_budget import PageBudget
from discovery_ingest.pvog.errors import PvogMappingError
from discovery_ingest.pvog.models import PvogBootstrap, PvogPage, PvogRecord, PvogSourcePath
from discovery_ingest.pvog.transport import Pacing, PvogTransport
from discovery_ingest.schemas import CatalogueBatchItem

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
        max_pages: int | None = None,
    ) -> Iterator[tuple[str, PvogRecord]]:
        """Yield ``(personal_matter_code, record)`` from the v7 Lebenslagen tree walk and paginated search.

        ``max_pages`` caps every GET, the bootstrap page included.
        """
        budget = PageBudget(max_pages=max_pages)
        bootstrap = self._fetch_bootstrap(ars, budget)
        if bootstrap is None:
            return
        paths = bootstrap.leaf_paths()
        seen_lb_ids: set[str] = set()
        for code in bootstrap.leaf_codes():
            for record in self._leaf_records(ars, code, budget):
                lb_id = record.dedupe_id
                if lb_id is None or lb_id in seen_lb_ids:
                    continue
                seen_lb_ids.add(lb_id)
                path = paths.get(code)
                if path is not None:
                    record.attach_source_path(path)
                yield code, record

    def fetch_personal_matter_vocabulary(self, *, ars: str = FEDERAL_ARS) -> list[str]:
        """Fetch the v7 facades bootstrap page and return its full leaf personalMatters vocabulary.

        Sorted ascending string order, deduplicated.
        """
        return self._fetch_page(_bootstrap_url(self._base_url, ars), PvogBootstrap).leaf_codes()

    def _fetch_bootstrap(self, ars: str, budget: PageBudget) -> PvogBootstrap | None:
        """Fetch the facades bootstrap page, or return ``None`` when the page cap allows no fetch."""
        if budget.exhausted:
            return None
        bootstrap = self._fetch_page(_bootstrap_url(self._base_url, ars), PvogBootstrap)
        budget.spend_page()
        return bootstrap

    def _leaf_records(self, ars: str, code: str, budget: PageBudget) -> Iterator[PvogRecord]:
        """Yield the rows of every search page of one Lebenslage code, until the last page or the page cap."""
        page_index = 0
        while not budget.exhausted:
            url = _build_v7_url(self._base_url, ars, personal_matter=code, facades=False, page=page_index)
            page = self._fetch_page(url, PvogPage)
            budget.spend_page()
            records, is_last = page.records_and_last
            yield from records
            if is_last or not records:
                return
            page_index += 1

    def _fetch_page(self, url: str, model: type[M]) -> M:
        """GET ``url`` and validate its JSON object as ``model``."""
        return model.model_validate(self._transport.get_json(url))


def _bootstrap_url(base_url: str, ars: str) -> str:
    """Return the facades bootstrap URL of the Lebenslagen tree for ``ars``."""
    return _build_v7_url(base_url, ars, personal_matter=BOOTSTRAP_PERSONAL_MATTER, facades=True)


def _build_v7_url(
    base_url: str,
    ars: str,
    *,
    personal_matter: str,
    facades: bool,
    page: int | None = None,
) -> str:
    """Build a v7 servicedescriptions search URL with stable query parameter order."""
    params: list[tuple[str, str]] = [
        ("personalMatters", personal_matter),
        ("facades", "true" if facades else "false"),
        ("size", str(V7_PAGE_SIZE)),
    ]
    if page is not None:
        params.append(("page", str(page)))
    query = urlencode(params)
    return f"{base_url.rstrip('/')}/v7/servicedescriptions/{ars}?{query}"


@dataclass(frozen=True, slots=True)
class PvogStash:
    """The PVOG facts a catalogue row keeps beside its payload, and the served mapping version that stamps the path."""

    mapping_version: str
    personal_matter_code: str | None = None
    personal_matter_path: PvogSourcePath | None = None


def map_pvog_record(record: PvogRecord, *, jurisdiction_id: UUID, stash: PvogStash) -> CatalogueBatchItem:
    """Map one PVOG Suchdienst row to a machine batch item, keeping the PVOG facts of ``stash`` in its raw payload.

    Later harvest maps only complete PVOG evidence through the served crosswalk, so the path is stored beside the
    Lebenslage code it was captured with, and stamped with the mapping version the crosswalk was served under.
    """
    external_id = _external_id_for_record(record)
    title = record.title
    if title is None:
        raise PvogMappingError("row has no title (title, name, or leistungsname)")
    raw_payload: dict[str, object] = dict(record.raw)
    raw_payload.update(_stashed(record, stash))
    return CatalogueBatchItem(
        source="pvog",
        external_id=external_id,
        jurisdiction_id=jurisdiction_id,
        title_i18n={"de": title},
        description_i18n={"de": record.description} if record.description else None,
        portal_url=record.portal_url,
        raw_payload=raw_payload,
    )


def _stashed(record: PvogRecord, stash: PvogStash) -> dict[str, object]:
    """Return the reserved keys of a row's stored payload: the Lebenslage code and, when complete, its path and version."""
    stashed: dict[str, object] = {}
    if stash.personal_matter_code is not None:
        stashed["_personal_matter_code"] = stash.personal_matter_code
    source_path = stash.personal_matter_path or record.source_path
    if source_path is None:
        return stashed
    if stash.personal_matter_code is not None and source_path.leaf_code not in {None, stash.personal_matter_code}:
        raise PvogMappingError("personal matter code does not match its PVOG source path")
    stashed["_pvog_source_path"] = source_path.as_raw()
    stashed["_pvog_category_mapping_version"] = stash.mapping_version
    return stashed


def _external_id_for_record(record: PvogRecord) -> str:
    if record.leika_key is not None:
        return f"pvog:leika:{record.leika_key}"
    if record.lb_id:
        return f"pvog:lb:{record.lb_id}"
    raise PvogMappingError("row has no external id (leikakeys or id)")
