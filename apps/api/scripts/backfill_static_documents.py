"""Backfill the description of each document and the notes of each requirement (S7)."""

from __future__ import annotations

import uuid

from app.models.document import Document, DocumentRequirement
from app.shared.static_content import StaticContentStore
from sqlalchemy import and_
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns


def _write_description(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the document description blob and its pointer."""


def _write_notes(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Stub until the green change: writes the requirement notes blob and its pointer."""


DESCRIPTION_SOURCE = ColumnSource(
    name="document.description",
    id_column=Document.id,
    pending=Document.description_storage_key.is_(None),
    pointer=PointerColumns(Document.description_storage_key, Document.description_sha256),
    writer=_write_description,
)
NOTES_SOURCE = ColumnSource(
    name="document_requirement.notes",
    id_column=DocumentRequirement.id,
    pending=and_(DocumentRequirement.notes_i18n.is_not(None), DocumentRequirement.notes_storage_key.is_(None)),
    pointer=PointerColumns(DocumentRequirement.notes_storage_key, DocumentRequirement.notes_sha256),
    writer=_write_notes,
)
SOURCES = (DESCRIPTION_SOURCE, NOTES_SOURCE)
