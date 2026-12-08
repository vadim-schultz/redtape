"""Dependency providers for the documents feature."""

from __future__ import annotations

from litestar.di import Provide
from sqlalchemy.orm import Session

from app.config import settings
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.documents.controllers.query import provide_document_list_query
from app.features.documents.repository import DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.document_lists import DocumentListService
from app.features.documents.services.documents import DocumentService
from app.features.documents.services.promotion import DocumentPromotion
from app.features.search.domain.params import RetrievalParams
from app.features.taxonomy.dependencies import router_dependencies as taxonomy_dependencies
from app.features.taxonomy.service import TaxonomyService
from app.shared.card.rating import RatingWeights


def provide_document_repository(session: Session) -> DocumentRepository:
    """Build the document repository on the request's database session."""
    return DocumentRepository(session)


def provide_member_candidate_repository(session: Session) -> PublicCandidateRepository:
    """Build the public candidate read model on the request's session, for the member cards of documents."""
    return PublicCandidateRepository(session)


def provide_document_service(
    document_repository: DocumentRepository, taxonomy_service: TaxonomyService
) -> DocumentService:
    """Build the document detail service on the repository and the taxonomy lookups."""
    return DocumentService(document_repository, taxonomy_service)


def provide_document_list_service(
    document_repository: DocumentRepository,
    taxonomy_service: TaxonomyService,
    member_candidate_repository: PublicCandidateRepository,
) -> DocumentListService:
    """Build the list service with the card assembler over the candidate read model and the taxonomy."""
    contexts = CardContextBuilder(
        member_candidate_repository, taxonomy_service, RetrievalParams.from_settings(settings).min_similarity
    )
    cards = DocumentCardAssembler(document_repository, contexts, taxonomy_service, RatingWeights.from_settings())
    return DocumentListService(document_repository, taxonomy_service, cards)


def provide_document_promotion(
    document_repository: DocumentRepository,
    taxonomy_service: TaxonomyService,
) -> DocumentPromotion:
    """Build the promotion workflow on the repository and the taxonomy lookups."""
    return DocumentPromotion(document_repository)


router_dependencies = {
    **taxonomy_dependencies,
    "document_repository": Provide(provide_document_repository, sync_to_thread=False),
    "member_candidate_repository": Provide(provide_member_candidate_repository, sync_to_thread=False),
    "document_service": Provide(provide_document_service, sync_to_thread=False),
    "document_list_service": Provide(provide_document_list_service, sync_to_thread=False),
    "document_promotion": Provide(provide_document_promotion, sync_to_thread=False),
    "document_query": Provide(provide_document_list_query, sync_to_thread=False),
}
