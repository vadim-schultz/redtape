"""Related documents of one document: the live members of its group as cards, most similar first."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from app.features.documents.repositories.related import DocumentRelatedRepository
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.documents import DocumentMoved
from app.schema.document.read import DocumentCard
from app.schema.document.related import DocumentRelatedResponse
from app.shared.locale import ResolvedLocale


class DocumentRelatedService:
    """Read the siblings of a document in its group as cards, most similar first."""

    def __init__(
        self,
        documents: DocumentRepository,
        related: DocumentRelatedRepository,
        cards: DocumentCardAssembler,
    ) -> None:
        """Bind the service to the document and related repositories and to the card assembler."""
        self._documents = documents
        self._related = related
        self._cards = cards

    def related_documents(
        self, *, document_id: UUID, locale: ResolvedLocale, limit: int
    ) -> DocumentRelatedResponse | DocumentMoved | None:
        """Return the related cards of a live document, its redirect when it is a tombstone, or ``None``."""
        if not self._documents.is_live(document_id):
            return self._moved(document_id)
        group_id = self._related.group_id_of(document_id)
        if group_id is None:
            return DocumentRelatedResponse(items=[], group_total=0)
        members = self._related.group_member_ids(group_id)
        ranked = self._ranked_siblings(document_id, members, limit)
        return DocumentRelatedResponse(items=self._cards_of(ranked, locale), group_total=len(members))

    def _moved(self, document_id: UUID) -> DocumentMoved | None:
        """Return the redirect of a tombstone to its survivor, or ``None`` when the survivor is not live."""
        survivor_id = self._documents.live_survivor_id(document_id)
        return None if survivor_id is None else DocumentMoved(survivor_id)

    def _ranked_siblings(self, document_id: UUID, members: Sequence[UUID], limit: int) -> list[UUID]:
        """Return up to ``limit`` members other than ``document_id``, the most similar first."""
        siblings = [member for member in members if member != document_id]
        scores = self._related.similarities(document_id, siblings)
        return _similarity_ranking(siblings, scores, limit)

    def _cards_of(self, ids: Sequence[UUID], locale: ResolvedLocale) -> list[DocumentCard]:
        """Return the cards of the live documents among ``ids``, in the order given."""
        live = self._documents.live_documents(set(ids))
        return self._cards.cards([live[item] for item in ids if item in live], locale=locale, category_codes=())


def _similarity_ranking(sibling_ids: Sequence[UUID], scores: Mapping[UUID, float], limit: int) -> list[UUID]:
    """Return at most ``limit`` sibling ids, the most similar first; a sibling with no score ranks last, by id."""
    ordered = sorted(
        sibling_ids,
        key=lambda sibling: (sibling not in scores, -scores.get(sibling, 0.0), sibling),
    )
    return ordered[:limit]
