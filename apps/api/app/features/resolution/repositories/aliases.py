"""Alias lookup: the documents that carry an alias with a given normalised text."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class AliasMatch:
    """A document with an alias that matched the looked-up text, and the confidence of that alias."""

    document_id: uuid.UUID
    confidence: float


def aliases_matching(session: Session, *, locale: str, normalized_text: str) -> list[AliasMatch]:
    """Return the aliases in ``locale`` whose normalised text equals ``normalized_text``."""
    raise NotImplementedError
