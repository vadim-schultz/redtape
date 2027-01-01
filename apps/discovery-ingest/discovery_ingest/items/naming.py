"""The naming run: read the undecided keys, name each batch with the model, and put its items (D1, step 8)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Protocol

from discovery_ingest.client.errors import DiscoveryMachineApiError
from discovery_ingest.client.items_api import ItemsAPI
from discovery_ingest.extract.llm.errors import LlmAuthError, LlmInvalidOutput, LlmQuotaExceeded, LlmRequestError
from discovery_ingest.items.answers import Names, parse_names
from discovery_ingest.items.grouping import group_names
from discovery_ingest.items.models import (
    NamingReport,
    RegistryItemIn,
    RegistryKeyRead,
    RegistryPutRequest,
    RegistryPutResponse,
)
from discovery_ingest.items.rules import KIND_SPECS, ItemKind, KindSpec, item_kind

BATCH_SIZE = 40
"""Titles per model call; a batch is one call and one ``PUT``."""
KEY_PAGE_SIZE = 200
"""Keys per ``GET /items/keys`` page."""
ANSWER_TRIES = 2
"""An unreadable answer is asked again once; a second unreadable answer skips the batch."""
_AUTH_STATUSES = frozenset({401, 403})
"""Statuses that refuse the machine key itself; the run stops on them, as on a quota error."""


class NamingModel(Protocol):
    """A chat model that answers one system prompt and one user prompt with text."""

    def answer(self, system: str, user: str) -> str:
        """Return the answer text."""
        ...


class RunStopped(Exception):
    """The run stopped on a quota or an auth error; ``report`` holds what the run did before it stopped."""

    def __init__(self, report: NamingReport, reason: str) -> None:
        """Keep the report and the reason."""
        super().__init__(reason)
        self.report = report
        self.reason = reason


def name_items(api: ItemsAPI, model: NamingModel, *, max_keys: int | None = None) -> NamingReport:
    """Name the undecided keys kind by kind and return the run's counts; raise :class:`RunStopped` on quota or auth."""
    report = NamingReport()
    keys = read_keys(api, max_keys)
    report.keys_seen = len(keys)
    report.keys_without_kind = sum(item_kind(key.key) is None for key in keys)
    try:
        for spec in KIND_SPECS:
            _name_kind(api, model, spec, [key for key in keys if item_kind(key.key) == spec.kind], report)
    except (LlmQuotaExceeded, LlmAuthError, DiscoveryMachineApiError) as err:
        raise RunStopped(report, str(err)) from err
    return report


def read_keys(api: ItemsAPI, max_keys: int | None) -> list[RegistryKeyRead]:
    """Return every undecided key, reading all pages, or the first ``max_keys`` of them."""
    keys: list[RegistryKeyRead] = []
    cursor: str | None = None
    while max_keys is None or len(keys) < max_keys:
        page = api.keys_page(cursor=cursor, limit=KEY_PAGE_SIZE)
        keys.extend(page.items)
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return keys if max_keys is None else keys[:max_keys]


def _name_kind(
    api: ItemsAPI, model: NamingModel, spec: KindSpec, keys: list[RegistryKeyRead], report: NamingReport
) -> None:
    for batch in _batches(keys):
        _name_batch(api, spec.kind, _ask(model, spec, batch), batch, report)


def _batches(keys: list[RegistryKeyRead]) -> Iterator[list[RegistryKeyRead]]:
    for start in range(0, len(keys), BATCH_SIZE):
        yield keys[start : start + BATCH_SIZE]


def _ask(model: NamingModel, spec: KindSpec, batch: list[RegistryKeyRead]) -> Names | None:
    """Return the names of ``batch``, or ``None`` when every answer was unreadable or the request failed."""
    user = "\n".join(f"{position}. {key.title}" for position, key in enumerate(batch, 1))
    for _ in range(ANSWER_TRIES):
        names = _answer_names(model, spec.system, user)
        if names is not None:
            return names
    return None


def _answer_names(model: NamingModel, system: str, user: str) -> Names | None:
    """Return the names of one answer, or ``None`` when the answer is unreadable or the request failed."""
    try:
        return parse_names(model.answer(system, user))
    except (LlmInvalidOutput, LlmRequestError):
        return None


def _name_batch(
    api: ItemsAPI, kind: ItemKind, names: Names | None, batch: list[RegistryKeyRead], report: NamingReport
) -> None:
    """Put the items and unnamed keys of one answered batch; a batch with no answer is counted and skipped."""
    if names is None:
        report.batches_failed += 1
        return
    items, unnamed = group_names(kind, names, batch)
    try:
        response = api.put(RegistryPutRequest(items=items, unnamed_keys=unnamed))
    except DiscoveryMachineApiError as err:
        if err.status_code in _AUTH_STATUSES:
            raise
        report.batches_failed += 1
        return
    _count(report, items, unnamed, response)


def _count(
    report: NamingReport, items: list[RegistryItemIn], unnamed: list[str], response: RegistryPutResponse
) -> None:
    report.items_sent += len(items)
    report.keys_unnamed += len(unnamed)
    report.names_refused += len(response.refused)
    report.conflicts += len(response.conflicts)
