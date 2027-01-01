"""Dependency providers for the documents feature."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Annotated, Final

from litestar.di import Provide
from litestar.params import Dependency
from sqlalchemy.orm import Session

from app.config import settings
from app.features.candidates.domain.links import sources_of
from app.features.candidates.repositories import PublicCandidateRepository
from app.features.candidates.services.card_context import CardContextBuilder
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader
from app.features.documents.controllers.query import provide_document_list_query
from app.features.documents.domain.item_page_port import ItemPagePort
from app.features.documents.domain.search_port import DocumentSearchPort
from app.features.documents.domain.sentence import SentenceWords, is_sentence_fragment
from app.features.documents.domain.summary_verbs import SUMMARY_FINITE_VERBS
from app.features.documents.repository import DocumentRelatedRepository, DocumentRepository
from app.features.documents.services.document_cards import DocumentCardAssembler
from app.features.documents.services.document_links import DocumentMemberReader, MemberReads
from app.features.documents.services.document_lists import DocumentListService
from app.features.documents.services.document_related import DocumentRelatedService
from app.features.documents.services.document_search import DocumentSearchPlanner
from app.features.documents.services.documents import DocumentReaders, DocumentService
from app.features.documents.services.item_search import ItemSearchPlanner
from app.features.documents.services.member_translations import MemberTranslationReader
from app.features.documents.services.promotion import DocumentPromotion
from app.features.documents.services.static_text import StaticTextReader
from app.features.items.dependencies import provide_item_page_service, provide_translation_lookup
from app.features.resolution.domain.fragment_words import CLAUSE_OPENERS
from app.features.resolution.repositories.groups import centroids
from app.features.search.dependencies import InjectedQueryEmbedder, provide_query_embedder
from app.features.search.domain.params import RetrievalParams
from app.features.search.domain.query_embedder import QueryEmbedder
from app.features.taxonomy.dependencies import router_dependencies as taxonomy_dependencies
from app.features.taxonomy.service import TaxonomyService
from app.shared.card.rating import RatingWeights
from app.shared.documents_source import DocumentsSource
from app.shared.object_store.http import InjectedObjectStore

_PlannerFactory = Callable[[QueryEmbedder, RetrievalParams, bool], DocumentSearchPort]
"""Build a search planner from the query embedder, the search parameters and the hybrid-search switch."""

InjectedDocumentSearch = Annotated[DocumentSearchPort, Dependency(skip_validation=True)]
"""The ``document_search`` dependency as a provider parameter; Litestar cannot validate a plain Protocol."""
InjectedItemPage = Annotated[ItemPagePort, Dependency(skip_validation=True)]
"""The ``item_page`` dependency: the item page reads of a registry document, provided by the items feature."""


SENTENCE_WORDS: Final = SentenceWords(finite_verbs=SUMMARY_FINITE_VERBS, clause_openers=CLAUSE_OPENERS)
"""The sentence rule's word lists: the summary finite verbs are owned here; the openers come from resolution (I7)."""


def _is_fragment(text: str) -> bool:
    """Return whether ``text`` reads as a sentence fragment, by the sentence rule with the resolution word lists."""
    return is_sentence_fragment(text, SENTENCE_WORDS)


def _card_contexts(
    member_candidate_repository: PublicCandidateRepository,
    taxonomy_service: TaxonomyService,
    object_store: InjectedObjectStore,
) -> CardContextBuilder:
    """Build the candidate card context over the read model, the taxonomy and the bundles, with the similarity cut-off."""
    return CardContextBuilder(
        member_candidate_repository,
        taxonomy_service,
        RetrievalParams.from_settings(settings).min_similarity,
        ExcerptBundleReader(object_store),
        object_store,
    )


def provide_document_repository(session: Session) -> DocumentRepository:
    """Build the document repository on the request's database session, for the configured documents source."""
    return DocumentRepository(session, settings.documents_source)


def provide_member_candidate_repository(session: Session) -> PublicCandidateRepository:
    """Build the public candidate read model on the request's session, for the member cards of documents."""
    return PublicCandidateRepository(session)


def provide_document_cards(
    document_repository: DocumentRepository,
    taxonomy_service: TaxonomyService,
    member_candidate_repository: PublicCandidateRepository,
    object_store: InjectedObjectStore,
) -> DocumentCardAssembler:
    """Build the card assembler over the candidate read model, the taxonomy, the rating weights, the fragment check and the store."""
    return DocumentCardAssembler(
        document_repository,
        _card_contexts(member_candidate_repository, taxonomy_service, object_store),
        taxonomy_service,
        RatingWeights.from_settings(),
        _is_fragment,
        object_store=object_store,
    )


def provide_static_text_reader(object_store: InjectedObjectStore) -> StaticTextReader:
    """Build the reader of the description and notes blobs on the request's object store (S14, D-40)."""
    return StaticTextReader(object_store)


def provide_document_member_reader(
    document_repository: DocumentRepository,
    member_candidate_repository: PublicCandidateRepository,
    taxonomy_service: TaxonomyService,
    object_store: InjectedObjectStore,
    static_texts: StaticTextReader,
) -> DocumentMemberReader:
    """Build the member reader on the document rows, the candidate reads, the card context, the bundles and the source rule."""
    reads = MemberReads(
        candidates=member_candidate_repository,
        contexts=_card_contexts(member_candidate_repository, taxonomy_service, object_store),
        sources_of=sources_of,
        screenshot_limit=settings.screenshot_keep_per_page,
        excerpts=ExcerptBundleReader(object_store),
    )
    return DocumentMemberReader(document_repository, reads, static_texts)


def provide_document_service(
    document_repository: DocumentRepository,
    document_cards: DocumentCardAssembler,
    document_members: DocumentMemberReader,
    object_store: InjectedObjectStore,
    static_texts: StaticTextReader,
    item_page: InjectedItemPage,
) -> DocumentService:
    """Build the document detail service on the repository, the card assembler and its optional readers."""
    readers = DocumentReaders(
        members=document_members,
        excerpts=ExcerptBundleReader(object_store),
        texts=static_texts,
        items=item_page,
        translations=MemberTranslationReader(document_repository, object_store),
    )
    return DocumentService(document_repository, document_cards, readers)


_SEARCH_PLANNERS: Final[Mapping[DocumentsSource, _PlannerFactory]] = {
    DocumentsSource.RESOLVED: DocumentSearchPlanner,
    DocumentsSource.REGISTRY: ItemSearchPlanner,
}
"""The search planner of each documents source: candidates and aliases for ``resolved``, registry items for ``registry``."""


def provide_document_search(query_embedder: InjectedQueryEmbedder) -> DocumentSearchPort:
    """Build the search planner of the configured documents source over the query embedder and the search settings."""
    planner = _SEARCH_PLANNERS[settings.documents_source]
    return planner(query_embedder, RetrievalParams.from_settings(settings), settings.search_hybrid_enabled)


def provide_document_list_service(
    document_repository: DocumentRepository,
    taxonomy_service: TaxonomyService,
    member_candidate_repository: PublicCandidateRepository,
    document_search: InjectedDocumentSearch,
    object_store: InjectedObjectStore,
) -> DocumentListService:
    """Build the list service with the card assembler over the candidate read model, the taxonomy and the search port."""
    cards = provide_document_cards(document_repository, taxonomy_service, member_candidate_repository, object_store)
    return DocumentListService(document_repository, taxonomy_service, cards, document_search)


def provide_document_promotion(
    document_repository: DocumentRepository,
    taxonomy_service: TaxonomyService,
    object_store: InjectedObjectStore,
) -> DocumentPromotion:
    """Build the promotion workflow on the repository, the taxonomy lookups and the store that holds the blobs."""
    return DocumentPromotion(document_repository, object_store=object_store)


def provide_document_related_repository(session: Session) -> DocumentRelatedRepository:
    """Build the related-documents repository on the request's session, with the centroid query and the embedding model."""
    return DocumentRelatedRepository(session, centroids, settings.embedding_model)


def provide_document_related_service(
    document_repository: DocumentRepository,
    document_related_repository: DocumentRelatedRepository,
    document_cards: DocumentCardAssembler,
) -> DocumentRelatedService:
    """Build the related-documents service on the document repository, the related repository and the card assembler."""
    return DocumentRelatedService(document_repository, document_related_repository, document_cards)


router_dependencies = {
    **taxonomy_dependencies,
    "document_repository": Provide(provide_document_repository, sync_to_thread=False),
    "member_candidate_repository": Provide(provide_member_candidate_repository, sync_to_thread=False),
    "document_cards": Provide(provide_document_cards, sync_to_thread=False),
    "static_texts": Provide(provide_static_text_reader, sync_to_thread=False),
    "document_members": Provide(provide_document_member_reader, sync_to_thread=False),
    "document_service": Provide(provide_document_service, sync_to_thread=False),
    "item_page": Provide(provide_item_page_service, sync_to_thread=False),
    "translation_lookup": Provide(provide_translation_lookup, sync_to_thread=False),
    "document_list_service": Provide(provide_document_list_service, sync_to_thread=False),
    "document_promotion": Provide(provide_document_promotion, sync_to_thread=False),
    "document_query": Provide(provide_document_list_query, sync_to_thread=False),
    "query_embedder": Provide(provide_query_embedder, sync_to_thread=False),
    "document_search": Provide(provide_document_search, sync_to_thread=False),
    "document_related_repository": Provide(provide_document_related_repository, sync_to_thread=False),
    "document_related_service": Provide(provide_document_related_service, sync_to_thread=False),
}
