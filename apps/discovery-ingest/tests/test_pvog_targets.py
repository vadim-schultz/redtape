"""PVOG row targets · a state row keeps its own external id, so one LeiKa key never merges two rows of two scopes."""

from __future__ import annotations

import uuid

import pytest
from discovery_ingest.catalogue_scope import STATE_SCOPES, Land
from discovery_ingest.pvog.errors import PvogMappingError
from discovery_ingest.pvog.mapping import PvogStash, map_pvog_record
from discovery_ingest.pvog.models import PvogRecord
from discovery_ingest.pvog.targets import StateTarget

STATE_JURISDICTION = uuid.UUID("22222222-2222-2222-2222-222222222209")


def _bavarian_row(row_id: str | None) -> PvogRecord:
    """Return a Bavarian service row that shares its LeiKa key with every other Bavarian row."""
    row: dict[str, object] = {
        "title": "Bayern",
        "leikakeys": ["99001040001000"],
        "arsFederalstate": ["09"],
    }
    if row_id is not None:
        row["id"] = row_id
    return PvogRecord.model_validate(row)


def test_map_pvog_record_gives_state_rows_distinct_ids_when_they_share_a_leika_key() -> None:
    """PVOG row targets · happy: two Bavarian rows with one LeiKa key get the ids pvog:09:lb:{id}, under the state jurisdiction."""
    target = StateTarget(STATE_JURISDICTION, STATE_SCOPES[Land.BY])

    items = [
        map_pvog_record(_bavarian_row(row_id), target=target, stash=PvogStash("category-contract-v1"))
        for row_id in ("LB-1", "LB-2")
    ]

    assert [item.external_id for item in items] == ["pvog:09:lb:LB-1", "pvog:09:lb:LB-2"]
    assert all(item.jurisdiction_id == STATE_JURISDICTION for item in items)


def test_map_pvog_record_rejects_a_state_row_without_a_record_id() -> None:
    """PVOG row targets · negative: a state row without a record id is refused, and no LeiKa id is used instead."""
    target = StateTarget(STATE_JURISDICTION, STATE_SCOPES[Land.BY])

    with pytest.raises(PvogMappingError, match="external id"):
        map_pvog_record(_bavarian_row(None), target=target, stash=PvogStash("category-contract-v1"))
