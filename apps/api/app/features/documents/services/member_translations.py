"""Read the translated members of documents: the title from the index row, the description from its object (S16)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.features.documents.domain.card import MemberTranslation
from app.features.documents.repository import DocumentRepository
from app.features.translation.adapters.translation_store import read_descriptions
from app.shared.object_store import ObjectStore


class MemberTranslationReader:
    """Build the translated member pairs of documents; a missing or unreadable description object raises (D-43)."""

    def __init__(self, repository: DocumentRepository, object_store: ObjectStore | None) -> None:
        """Bind the reader to the document ``repository`` and the store that holds the description objects."""
        self._repo = repository
        self._object_store = object_store

    def of_documents(self, document_ids: Sequence[UUID], code: str) -> dict[UUID, list[MemberTranslation]]:
        """Return the translated title and description in ``code`` of each member of each document, one read per member."""
        pointers = self._repo.member_translation_pointers_in(document_ids, code)
        descriptions = read_descriptions(
            self._object_store,
            {
                row.candidate_id: row.storage_key
                for group in pointers.values()
                for row in group
                if row.title is not None
            },
        )
        return {
            document_id: [
                MemberTranslation(row.candidate_id, row.title, descriptions.get(row.candidate_id)) for row in group
            ]
            for document_id, group in pointers.items()
        }
