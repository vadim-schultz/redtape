"""Use case of ``GET /entries``: one page of distinct entry texts, each with its decision and the approved version (D2)."""

from __future__ import annotations

from pydantic import TypeAdapter

from app.features.items.repositories.entry_list import EntryListRepository
from app.models.items import EntryDecision
from app.schema.items.machine import DecisionOutcome, EntriesResponse, EntryDecisionSummary, EntryRead

_OUTCOME: TypeAdapter[DecisionOutcome] = TypeAdapter(DecisionOutcome)
"""Narrow a stored outcome to its literal values; the database check constraint allows no other value."""


class EntryListService:
    """Page the distinct entry texts with their decisions, and report the linker version that may write."""

    def __init__(self, repository: EntryListRepository, *, approved_linker_version: str | None) -> None:
        """Bind the service to ``repository`` and to the linker version the API approves."""
        self._repo = repository
        self._approved = approved_linker_version

    def list_entries(self, *, cursor: str | None, limit: int) -> EntriesResponse:
        """Return one page after ``cursor``; ``next_cursor`` is the last hash of a full page, else ``None``."""
        page = self._repo.text_page(after=cursor, limit=limit)
        decisions = self._repo.decisions([text_hash for text_hash, _, _ in page])
        entries = _entries(page, decisions)
        next_cursor = entries[-1].text_sha256 if len(entries) == limit else None
        return EntriesResponse(entries=entries, approved_linker_version=self._approved, next_cursor=next_cursor)


def _entries(page: list[tuple[str, str, int]], decisions: dict[str, tuple[EntryDecision, int]]) -> list[EntryRead]:
    """Return one row for each text of ``page``, with the decision stored for it."""
    return [
        EntryRead(
            text_sha256=text_hash, text=text, service_count=count, decision=decision_summary(decisions.get(text_hash))
        )
        for text_hash, text, count in page
    ]


def decision_summary(decided: tuple[EntryDecision, int] | None) -> EntryDecisionSummary | None:
    """Return the summary of a stored decision, or ``None`` when the text has none."""
    return None if decided is None else summary_of(decided)


def summary_of(decided: tuple[EntryDecision, int]) -> EntryDecisionSummary:
    """Return the summary of a stored decision and its link count."""
    row, link_count = decided
    return EntryDecisionSummary(
        linker_version=row.linker_version,
        candidates_sha256=row.candidates_sha256,
        outcome=_OUTCOME.validate_python(row.outcome),
        attempts=row.attempts,
        link_count=link_count,
    )
