"""Read models of the members of a document: the candidates behind it, each with its own assignment."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.resolution import AssignmentMethod
from app.schema.candidate.read import CandidateFlags
from app.schema.taxonomy.read import CategoryTagRead
from app.shared.locale import DEFAULT_LOCALE


class DocumentMemberCard(BaseModel):
    """One candidate behind a document as a card; ``method`` and ``confidence`` are its assignment to the document.

    ``title`` and ``description`` are in ``text_locale``: the response language when the member has it, else German (I3).
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    key: str
    title: str
    description: str | None
    text_locale: str = DEFAULT_LOCALE
    categories: list[CategoryTagRead]
    flags: CandidateFlags
    rating: float
    method: AssignmentMethod
    confidence: float


class DocumentMemberRead(BaseModel):
    """One candidate behind a document; ``confidence`` and ``method`` are those of its assignment to the document.

    ``id`` is the candidate id. A member keeps its own confidence, so a candidate that was absorbed into a document
    with a weak match stays visible with that weak score. ``title`` is in ``text_locale`` (I3).
    """

    model_config = ConfigDict(from_attributes=False)

    id: UUID
    key: str
    title: str
    text_locale: str = DEFAULT_LOCALE
    confidence: float
    method: AssignmentMethod


class DocumentMemberListResponse(BaseModel):
    """The candidates behind one document, the strongest assignment first."""

    model_config = ConfigDict(from_attributes=False)

    items: list[DocumentMemberRead]
