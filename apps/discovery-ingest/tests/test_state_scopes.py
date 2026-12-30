"""State scopes · the sixteen Länder, each with its ARS, and the refusal of an unknown land."""

from __future__ import annotations

import discovery_ingest.catalogue_scope as catalogue_scope
import pytest

EXPECTED_STATES: tuple[tuple[str, str, str], ...] = (
    ("SH", "01", "010020000000"),
    ("HH", "02", "020000000000"),
    ("NI", "03", "032410001001"),
    ("HB", "04", "040110000000"),
    ("NW", "05", "051110000000"),
    ("HE", "06", "064140000000"),
    ("RP", "07", "073150000000"),
    ("BW", "08", "081110000000"),
    ("BY", "09", "091620000000"),
    ("SL", "10", "100410100100"),
    ("BE", "11", "110000000000"),
    ("BB", "12", "120540000000"),
    ("MV", "13", "130040000000"),
    ("SN", "14", "146120000000"),
    ("ST", "15", "150030000000"),
    ("TH", "16", "160510000000"),
)


def test_state_scopes_name_the_sixteen_states() -> None:
    """State scopes · happy: the table holds the sixteen states in code order, each ARS 12 digits and starting with its code."""
    scopes = catalogue_scope.STATE_SCOPES

    assert [(land.value, scope.code, scope.ars) for land, scope in scopes.items()] == list(EXPECTED_STATES)
    for _land, scope in scopes.items():
        assert len(scope.ars) == 12 and scope.ars.isdigit()
        assert scope.ars.startswith(scope.code)


def test_an_unknown_land_has_no_state_scope() -> None:
    """State scopes · negative: a land that is not one of the sixteen states raises ValueError."""
    with pytest.raises(ValueError):
        catalogue_scope.Land("XX")
