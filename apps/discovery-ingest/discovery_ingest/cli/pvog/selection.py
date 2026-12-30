"""The scope of one ``pvog run``: the federal crawl, every state, or one state; chosen and checked before any request."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from uuid import UUID

from pydantic import TypeAdapter, ValidationError

from discovery_ingest.catalogue_scope import STATE_SCOPES, Land, StateScope
from discovery_ingest.pvog.targets import FederalTarget, RowTarget, StateTarget

ALL_STATES = "all"
STATE_IDS_ADAPTER: TypeAdapter[dict[str, UUID]] = TypeAdapter(dict[str, UUID])
"""Parses the JSON object of state codes to jurisdiction ids, as the STATE_JURISDICTION_IDS variable holds it."""
VALID_LANDS = (ALL_STATES, *(land.value for land in Land))


class SelectionError(ValueError):
    """The scope options of a run do not select one crawl; the message names what to pass instead."""


@dataclass(frozen=True, slots=True)
class CrawlSelection:
    """The scope options of one run: the land (``None`` for the federal crawl), the federal jurisdiction and the state ids."""

    land: str | None
    jurisdiction_id: UUID | None
    state_ids: str | None


Selection = Callable[[CrawlSelection], tuple[RowTarget, ...]]


def select_targets(selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return the targets the run crawls, in the order they are crawled."""
    return _variant(selection.land)(selection)


def _variant(land: str | None) -> Selection:
    """Return the selection that ``land`` names: the federal crawl, all sixteen states, or one state."""
    if land is None:
        return _federal
    if land == ALL_STATES:
        return _all_states
    return partial(_one_state, land)


def _federal(selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return the federal target, which needs the country jurisdiction id."""
    if selection.jurisdiction_id is None:
        raise SelectionError("pass --jurisdiction-id for the federal crawl, or --land for one state or all states")
    return (FederalTarget(selection.jurisdiction_id),)


def _all_states(selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return one target per state, each under the jurisdiction id that the state ids name."""
    _refuse_jurisdiction_id(selection, "--land all takes the state ids, not --jurisdiction-id")
    ids = _state_ids(selection.state_ids)
    _check_exact_codes(ids)
    return tuple(StateTarget(ids[scope.code], scope) for scope in STATE_SCOPES.values())


def _one_state(land: str, selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return the target of one named state, whose jurisdiction id comes from the state ids."""
    scope = _scope_of(land)
    _refuse_jurisdiction_id(
        selection, "--jurisdiction-id is for the federal crawl only; a state takes its id from --state-ids"
    )
    ids = _state_ids(selection.state_ids)
    if scope.code not in ids:
        raise SelectionError(f"--state-ids has no jurisdiction id for state {scope.code}")
    return (StateTarget(ids[scope.code], scope),)


def _scope_of(land: str) -> StateScope:
    """Return the state named by its abbreviation, or refuse the land and name the valid values."""
    try:
        return STATE_SCOPES[Land(land)]
    except ValueError as err:
        raise SelectionError(f"unknown --land {land}; valid values: {', '.join(VALID_LANDS)}") from err


def _refuse_jurisdiction_id(selection: CrawlSelection, message: str) -> None:
    """Refuse a federal jurisdiction id on a state selection."""
    if selection.jurisdiction_id is not None:
        raise SelectionError(message)


def _state_ids(raw: str | None) -> dict[str, UUID]:
    """Parse the JSON state ids, which the run needs for every state it crawls."""
    if raw is None:
        raise SelectionError("--land needs the state jurisdiction ids: set STATE_JURISDICTION_IDS or pass --state-ids")
    try:
        return STATE_IDS_ADAPTER.validate_json(raw)
    except ValidationError as err:
        raise SelectionError("--state-ids must be a JSON object from state code to jurisdiction id") from err


def _check_exact_codes(ids: dict[str, UUID]) -> None:
    """Require exactly the sixteen state codes, and name the missing and the unknown ones."""
    expected = {scope.code for scope in STATE_SCOPES.values()}
    missing = sorted(expected - set(ids))
    unknown = sorted(set(ids) - expected)
    if missing or unknown:
        raise SelectionError(f"--state-ids must name the sixteen state codes; missing {missing}, unknown {unknown}")
