"""Read the ids of a model's reply: the last JSON object with an ``ids`` list, kept to the numbers of the list (D2, step 5)."""

from __future__ import annotations

import json
import re

IDS_OBJECT = re.compile(r'\{[^{}]*"ids"[^{}]*\}')
"""A flat JSON object that holds an ``ids`` key; the probe took the last one of a reply."""


def parse_ids(text: str, count: int) -> tuple[int, ...] | None:
    """Return the sorted distinct numbers from 1 to ``count`` that the last ``ids`` object names, or ``None`` if none."""
    found = IDS_OBJECT.findall(text)
    if not found:
        return None
    numbers = _numbers(found[-1])
    if numbers is None:
        return None
    return tuple(sorted({number for number in numbers if 1 <= number <= count}))


def _numbers(candidate: str) -> list[int] | None:
    """Return the numbers of the ``ids`` list of ``candidate``, or ``None`` when it holds no such list."""
    try:
        data: object = json.loads(candidate)
    except ValueError:
        return None
    ids = data.get("ids") if isinstance(data, dict) else None
    if not isinstance(ids, list):
        return None
    return [number for number in map(_as_number, ids) if number is not None]


def _as_number(value: object) -> int | None:
    """Return ``value`` as an integer when it is one, or a string of digits; ``None`` otherwise."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return int(value) if isinstance(value, str) and value.isdigit() else None
