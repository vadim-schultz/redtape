"""The level of a source on an item page: ``DE`` for the country or a state code ``01`` to ``16`` (D3a, I3)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Annotated, Final

from pydantic import StringConstraints

from app.models.jurisdiction import JurisdictionKind

COUNTRY_LEVEL: Final = "DE"
"""The level of a country row, which is the first of every ordered list of levels."""
SourceLevel = Annotated[str, StringConstraints(pattern=r"^(DE|0[1-9]|1[0-6])$")]
"""A level of a line: ``DE`` or a state code, checked by the pattern wherever a page is validated."""
STATE_CODE_PREFIX: Final = r"^(0[1-9]|1[0-6])"
"""The start of a jurisdiction code that names a state; the repository reads the same rule in SQL."""
_STATE_CODE: Final = re.compile(STATE_CODE_PREFIX)


def source_level_of(kind: JurisdictionKind, code: str | None) -> SourceLevel:
    """Return the level of a jurisdiction row, or raise ``ValueError`` when a non-country row has no state code."""
    if kind is JurisdictionKind.COUNTRY:
        return COUNTRY_LEVEL
    match = _STATE_CODE.match(code or "")
    if match is None:
        raise ValueError(f"no state code in the jurisdiction code {code!r}")
    return match.group(1)


def ordered_levels(levels: Iterable[SourceLevel]) -> list[SourceLevel]:
    """Return the distinct levels, ``DE`` first and then the state codes in ascending order."""
    return sorted(set(levels), key=lambda level: (level != COUNTRY_LEVEL, level))
