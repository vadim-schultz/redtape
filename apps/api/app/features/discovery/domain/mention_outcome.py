"""Outcome of recording one mention: whether it created its candidate and its mention."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class MentionOutcome:
    """Whether recording one item created its candidate and its mention."""

    candidate_id: UUID
    candidate_created: bool
    mention_created: bool
