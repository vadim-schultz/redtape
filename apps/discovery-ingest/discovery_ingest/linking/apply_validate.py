"""Validate the whole reviewed file before any write: every answer is yes, no or empty, and every yes row names a document (D2, step 12)."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import ValidationError

from discovery_ingest.items.models import RegistryItemIn
from discovery_ingest.linking.apply_read import ProposalError, ProposalRow

ANSWERS = frozenset({"yes", "no", ""})
"""The answers that the owner may write under ``approved``; an empty answer is not yet reviewed."""


def approved_items(rows: Sequence[ProposalRow]) -> list[RegistryItemIn]:
    """Return one document item per ``yes`` row, with no keys; any bad row raises :class:`ProposalError` with all of them."""
    problems = [problem for row in rows for problem in _problems(row)]
    if problems:
        raise ProposalError(problems)
    return [_item(row) for row in rows if row.approved == "yes"]


def _problems(row: ProposalRow) -> list[str]:
    """Return the reasons that ``row`` cannot be applied: an unknown answer, or a yes row with an invalid name."""
    if row.approved not in ANSWERS:
        return [f"row {row.row} has the answer {row.approved!r}; write yes or no"]
    if row.approved != "yes":
        return []
    return _name_problems(row)


def _name_problems(row: ProposalRow) -> list[str]:
    """Return the reason that the name of a yes row is not valid, or nothing when the item model accepts it."""
    try:
        _item(row)
    except ValidationError as err:
        return [f"row {row.row} has no valid name: {err.errors()[0]['msg']}"]
    return []


def _item(row: ProposalRow) -> RegistryItemIn:
    """Return the document item of a yes row, with no service keys: the name is validated by the item model."""
    return RegistryItemIn(name=row.name, item_kind="document", keys=[])
