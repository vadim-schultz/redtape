"""The German title of a service key: the federal row first, then the lowest external id that has a title."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

_STATE_EXTERNAL_ID = re.compile(r"^pvog:[0-9]{2}:lb:")


@dataclass(frozen=True, slots=True)
class KeyTitleRow:
    """One catalogue row that carries a service key: its external id and its German title, if any."""

    external_id: str
    title: str | None


def _is_state_row(row: KeyTitleRow) -> bool:
    """Return whether ``row`` is one state row (``pvog:{state}:lb:{id}``), which a federal row outranks."""
    return _STATE_EXTERNAL_ID.match(row.external_id) is not None


def pick_key_title(rows: Sequence[KeyTitleRow]) -> str | None:
    """Return the German title of the federal row, else of the lowest external id; ``None`` when no row has one."""
    titled = [row for row in rows if row.title is not None and row.title.strip()]
    if not titled:
        return None
    best = min(titled, key=lambda row: (_is_state_row(row), row.external_id))
    return best.title
