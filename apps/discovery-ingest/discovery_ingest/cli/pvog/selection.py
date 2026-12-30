"""The scope of one ``pvog run``: the federal crawl or one state, chosen and checked before any request is sent."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from pydantic import TypeAdapter, ValidationError

from discovery_ingest.catalogue_scope import STATE_SCOPES, Land
from discovery_ingest.pvog.targets import FederalTarget, RowTarget, StateTarget

STATE_IDS_ADAPTER: TypeAdapter[dict[str, UUID]] = TypeAdapter(dict[str, UUID])
"""Parses the JSON object of state codes to jurisdiction ids, as the STATE_JURISDICTION_IDS variable holds it."""
VALID_LANDS = ("all", *(land.value for land in Land))


class SelectionError(ValueError):
    """The scope options of a run do not select one crawl; the message names what to pass instead."""


@dataclass(frozen=True, slots=True)
class CrawlSelection:
    """The scope options of one run: the land (``None`` for the federal crawl), the federal jurisdiction and the state ids."""

    land: str | None
    jurisdiction_id: UUID | None
    state_ids: str | None


def select_targets(selection: CrawlSelection) -> tuple[RowTarget, ...]:
    """Return the targets the run crawls: the federal scope when no land is named, otherwise the named state."""
    if selection.land is None:
        return (_federal_target(selection.jurisdiction_id),)
    return (_state_target(selection.land, selection),)


def _federal_target(jurisdiction_id: UUID | None) -> FederalTarget:
    """Return the federal target, which needs the country jurisdiction id."""
    if jurisdiction_id is None:
        raise SelectionError("pass --jurisdiction-id for the federal crawl, or --land for one state")
    return FederalTarget(jurisdiction_id)


def _state_target(land: str, selection: CrawlSelection) -> StateTarget:
    """Return the target of one named state, whose jurisdiction id comes from the state ids."""
    named = _land_of(land)
    if named is None:
        raise SelectionError(f"unknown --land {land}; valid values: {', '.join(VALID_LANDS)}")
    if selection.jurisdiction_id is not None:
        raise SelectionError("--jurisdiction-id is for the federal crawl only; a state takes its id from --state-ids")
    scope = STATE_SCOPES[named]
    return StateTarget(_state_jurisdiction(scope.code, selection.state_ids), scope)


def _land_of(value: str) -> Land | None:
    """Return the state named by its abbreviation, or ``None`` when no state has that abbreviation."""
    try:
        return Land(value)
    except ValueError:
        return None


def _state_jurisdiction(code: str, state_ids: str | None) -> UUID:
    """Return the jurisdiction id of the state with ``code``, read from the JSON state ids."""
    if state_ids is None:
        raise SelectionError("--land needs the state jurisdiction ids: set STATE_JURISDICTION_IDS or pass --state-ids")
    try:
        ids = STATE_IDS_ADAPTER.validate_json(state_ids)
    except ValidationError as err:
        raise SelectionError("--state-ids must be a JSON object from state code to jurisdiction id") from err
    if code not in ids:
        raise SelectionError(f"--state-ids has no jurisdiction id for state {code}")
    return ids[code]
