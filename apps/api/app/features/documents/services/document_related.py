"""Related documents of one document: the live members of its group as cards, most similar first."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.documents.repositories.related import DocumentRelatedRepository
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.documents import DocumentMoved
from app.schema.document.related import DocumentRelatedResponse
from app.shared.locale import ResolvedLocale


class DocumentRelatedService:
    """Read the siblings of a document in its group as cards, most similar first."""

    def __init__(
        self,
        documents: DocumentRepository,
        related: DocumentRelatedRepository,
        cards: DocumentCardAssembler,
        model: str,
    ) -> None:
        """Bind the service to the document and related repositories, the card assembler and the embedding model."""
        self._documents = documents
        self._related = related
        self._cards = cards
        self._model = model

    def related_documents(
        self, *, document_id: UUID, locale: ResolvedLocale, limit: int
    ) -> DocumentRelatedResponse | DocumentMoved | None:
        """Return the related cards of a live document, its redirect when it is a tombstone, or ``None``."""
        if not self._documents.is_live(document_id):
            return self._moved(document_id)
        group_id = self._related.group_id_of(document_id)
        if group_id is None:
            return DocumentRelatedResponse(items=[], group_total=0)
        return self._group_cards(document_id, group_id, locale=locale, limit=limit)

    def _moved(self, document_id: UUID) -> DocumentMoved | None:
        """Return the redirect of a tombstone to its survivor, or ``None`` when the survivor is not live."""
        survivor_id = self._documents.live_survivor_id(document_id)
        return None if survivor_id is None else DocumentMoved(survivor_id)

    def _group_cards(
        self, document_id: UUID, group_id: UUID, *, locale: ResolvedLocale, limit: int
    ) -> DocumentRelatedResponse:
        """Return up to ``limit`` siblings of ``document_id`` in ``group_id`` as cards, and the size of the group."""
        members = self._related.group_member_ids(group_id)
        siblings = [member for member in members if member != document_id]
        scores = self._related.similarities(document_id, siblings, model=self._model)
        ranked = _similarity_ranking(siblings, scores, limit)
        live = self._documents.live_documents(set(ranked))
        documents = [live[item] for item in ranked if item in live]
        return DocumentRelatedResponse(
            items=self._cards.cards(documents, locale=locale, category_codes=()),
            group_total=len(members),
        )


def _similarity_ranking(sibling_ids: Sequence[UUID], scores: Mapping[UUID, float], limit: int) -> list[UUID]:
    """Return at most ``limit`` sibling ids, the most similar first; a sibling with no score ranks last, by id."""
    ordered = sorted(
        sibling_ids,
        key=lambda sibling: (sibling not in scores, -scores.get(sibling, 0.0), sibling),
    )
    return ordered[:limit]
