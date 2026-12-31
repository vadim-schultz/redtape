"""Item page of the document detail: source levels, page lines and the used-for route (D3a)."""

from __future__ import annotations

import pytest
from app.models.jurisdiction import JurisdictionKind
from app.schema.items.level import ordered_levels, source_level_of


def test_source_level_of_a_district_is_its_state() -> None:
    """A district gives its state, a country gives DE, and the levels order DE first then the state codes."""
    assert source_level_of(JurisdictionKind.REGION, "09162") == "09"
    assert source_level_of(JurisdictionKind.COUNTRY, "DE") == "DE"
    assert ordered_levels(["09", "DE", "05", "09"]) == ["DE", "05", "09"]


def test_source_level_of_a_region_without_code_is_rejected() -> None:
    """A region row without a usable state code has no level, so the rule raises ValueError."""
    with pytest.raises(ValueError, match="no state code"):
        source_level_of(JurisdictionKind.REGION, None)
