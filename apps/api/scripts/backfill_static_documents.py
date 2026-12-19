"""Backfill the description of each document and the notes of each requirement (S7)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Final

from app.features.documents.services.promotion import DESCRIPTION_KIND, NOTES_KIND, put_text_map
from app.models.document import Document, DocumentRequirement
from app.shared.static_content import StaticContentStore
from pydantic import TypeAdapter
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from scripts.backfill_common import ColumnSource, PointerColumns, run_cli

DESCRIPTION: Final = "Backfill the document descriptions and requirement notes into R2 (S7)."
_TEXT_MAP: Final[TypeAdapter[dict[str, str]]] = TypeAdapter(dict[str, str])


def _write_description(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the description of document ``row_id`` as a blob, then point the document at it."""
    document = session.get(Document, row_id, with_for_update=True, populate_existing=True)
    if document is None or document.description_storage_key is not None:
        return
    texts = _TEXT_MAP.validate_python(document.description_i18n)
    document.set_description_pointer(put_text_map(blobs, DESCRIPTION_KIND, document.id, texts))


def _write_notes(session: Session, blobs: StaticContentStore, row_id: uuid.UUID) -> None:
    """Put the notes of requirement ``row_id`` as a blob, then point the requirement at it."""
    requirement = session.get(DocumentRequirement, row_id, with_for_update=True, populate_existing=True)
    if requirement is None or requirement.notes_i18n is None or requirement.notes_storage_key is not None:
        return
    texts = _TEXT_MAP.validate_python(requirement.notes_i18n)
    requirement.set_notes_pointer(put_text_map(blobs, NOTES_KIND, requirement.id, texts))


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
    pending=and_(
        func.jsonb_typeof(DocumentRequirement.notes_i18n) == "object",
        DocumentRequirement.notes_storage_key.is_(None),
    ),
    pointer=PointerColumns(DocumentRequirement.notes_storage_key, DocumentRequirement.notes_sha256),
    writer=_write_notes,
)
SOURCES: Final[tuple[ColumnSource, ...]] = (DESCRIPTION_SOURCE, NOTES_SOURCE)


def main(argv: Sequence[str] | None = None) -> int:
    """Backfill the document descriptions, then the requirement notes, and print one line per column."""
    return run_cli(argv, DESCRIPTION, SOURCES)


if __name__ == "__main__":
    raise SystemExit(main())
