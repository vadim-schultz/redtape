"""Read the naming model's answer: the name of each numbered title in its JSON object (D1, step 8)."""

from __future__ import annotations

import json
import re

from discovery_ingest.items.models import MAX_NAME_LENGTH

Names = dict[int, str | None]
"""The name of each title of a batch, by its 1-based position; ``None`` names no item."""
_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def parse_names(text: str) -> Names | None:
    """Return the name of each numbered title in the JSON object of ``text``, or ``None`` when it holds none."""
    data = _json_object(text)
    if data is None:
        return None
    return {int(number): _clean(value) for number, value in data.items() if number.isdigit()}


def _json_object(text: str) -> dict[str, object] | None:
    """Return the first JSON object in ``text`` with string keys, or ``None`` when there is none."""
    found = _JSON_OBJECT.search(text)
    try:
        data: object = json.loads(found[0]) if found is not None else None
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _clean(value: object) -> str | None:
    """Return the name with its whitespace collapsed and its length capped, or ``None`` for a null or empty answer."""
    if not isinstance(value, str):
        return None
    name = " ".join(value.split())[:MAX_NAME_LENGTH]
    return None if not name or name.lower() == "null" else name
