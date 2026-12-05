"""Result values of suggestion creation and duplicate detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.models.suggestion import Suggestion


@dataclass(frozen=True)
class Conflict:
    """A catalogue entity that already matches an incoming suggestion (D4)."""

    type: Literal["document", "suggestion", "document_requirement"]
    id: UUID


@dataclass(frozen=True)
class SubmissionResult:
    """Outcome of `SuggestionService.create`: the row, and whether it's an idempotent replay (D8)."""

    suggestion: Suggestion
    replayed: bool
