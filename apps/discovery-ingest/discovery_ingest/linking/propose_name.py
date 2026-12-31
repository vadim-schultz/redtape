"""Name the private candidates with the naming model: numbered texts, forty per call, and the prompt of the proposal (D2, step 11)."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Protocol

from discovery_ingest.items.models import EntryRead

NAMING_BATCH = 40
"""Texts per naming call, the batch size of the item naming run."""
PRIVATE_NAMING_SYSTEM = (
    "You get numbered entries from lists of required documents of German public services. For each entry, give "
    "the short German name of the document the applicant must bring, when a private person or body can issue or write "
    "it (for example 'Wohnungsgeberbestätigung', 'Vollmacht', 'Arbeitgeberbescheinigung'). Use null for an application "
    'form, a general word, a fragment or anything else. Answer with JSON only: {"<number>": "<name or null>"}.'
)
"""The system prompt of the proposal; it is new and unmeasured, so the owner checks every name it proposes (N-22)."""


class NamingPort(Protocol):
    """Answer one question of the naming model: the system prompt and the user message, as text."""

    def answer(self, system: str, user: str) -> str:
        """Return the text of the answer."""
        ...


def name_texts(entries: Sequence[EntryRead], naming: NamingPort) -> list[tuple[EntryRead, str]]:
    """Return each entry that the model named, with its name; an entry with no usable name is left out."""
    named: list[tuple[EntryRead, str]] = []
    for start in range(0, len(entries), NAMING_BATCH):
        batch = entries[start : start + NAMING_BATCH]
        names = _names_of(naming.answer(PRIVATE_NAMING_SYSTEM, _listing(batch)), len(batch))
        named += [(entry, names[number]) for number, entry in enumerate(batch, start=1) if number in names]
    return named


def one_line(text: str) -> str:
    """Return ``text`` with every run of whitespace, tabs and newlines included, made into one space."""
    return " ".join(text.split())


def _listing(batch: Sequence[EntryRead]) -> str:
    """Return the numbered texts of one batch, one per line."""
    return "\n".join(f"{number}. {one_line(entry.text)}" for number, entry in enumerate(batch, start=1))


def _names_of(answer: str, count: int) -> dict[int, str]:
    """Return the usable names of an answer, by their number in the batch; an answer with no JSON object names nothing."""
    names: dict[int, str] = {}
    for key, value in _json_object(answer).items():
        number = _number(key, count)
        if number is not None and isinstance(value, str) and value.strip():
            names[number] = one_line(value)
    return names


def _json_object(answer: str) -> dict[str, object]:
    """Return the first JSON object of ``answer``, or nothing when it has none that parses."""
    found = re.search(r"\{.*\}", answer, re.DOTALL)
    if found is None:
        return {}
    try:
        parsed: object = json.loads(found.group(0))
    except json.JSONDecodeError:
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {str(key): value for key, value in parsed.items()}


def _number(key: str, count: int) -> int | None:
    """Return the number of a key of the answer when it names one of the ``count`` texts of the batch."""
    if not key.isdigit():
        return None
    number = int(key)
    return number if 1 <= number <= count else None
