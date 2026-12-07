"""Alias lookup: the documents that carry an alias with a given normalised text."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models.resolution import DocumentAlias


@dataclass(frozen=True, slots=True)
class AliasMatch:
    """A document with an alias that matched the looked-up text, and the confidence of that alias."""

    document_id: uuid.UUID
    confidence: float


def aliases_matching(session: Session, *, locale: str, normalized_text: str) -> list[AliasMatch]:
    """Return the aliases in ``locale`` whose normalised text equals ``normalized_text``."""
    return [
        AliasMatch(document_id=document_id, confidence=confidence)
        for document_id, confidence in session.execute(_matching(locale, normalized_text)).all()
    ]


def _matching(locale: str, normalized_text: str) -> Select:
    """Return the document and confidence of each alias with ``locale`` and ``normalized_text``."""
    return select(DocumentAlias.document_id, DocumentAlias.confidence).where(
        DocumentAlias.locale == locale, DocumentAlias.normalized_text == normalized_text
    )
