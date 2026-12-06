"""Dependency providers for the suggestions feature."""

from __future__ import annotations

from litestar.di import Provide
from sqlalchemy.orm import Session

from app.features.auth.dependencies import router_dependencies as auth_dependencies
from app.features.documents.dependencies import router_dependencies as document_dependencies
from app.features.documents.services.promotion import DocumentPromotion
from app.features.events.dependencies import router_dependencies as event_dependencies
from app.features.events.service import EventLogService
from app.features.suggestions.controllers.query import provide_suggestion_list_query
from app.features.suggestions.controllers.submission import provide_submission
from app.features.suggestions.repository import SuggestionRepository
from app.features.suggestions.services.kind_dispatch import HandlerDeps
from app.features.suggestions.services.suggestion import SuggestionService
from app.features.suggestions.services.suggestion_handlers import build_dispatch
from app.features.suggestions.services.transitions import SuggestionTransitions
from app.features.taxonomy.service import TaxonomyService


def provide_suggestion_repository(session: Session) -> SuggestionRepository:
    """Bind a suggestion repository to the request's session."""
    return SuggestionRepository(session)


def provide_suggestion_service(
    suggestion_repository: SuggestionRepository,
    document_promotion: DocumentPromotion,
    taxonomy_service: TaxonomyService,
    event_log_service: EventLogService,
) -> SuggestionService:
    """Assemble the suggestion service from its per-kind handlers, transitions and event log."""
    handlers = build_dispatch(HandlerDeps(document_promotion, taxonomy_service, suggestion_repository))
    transitions = SuggestionTransitions(suggestion_repository, handlers, event_log_service)
    return SuggestionService(suggestion_repository, document_promotion, handlers, transitions, event_log_service)


router_dependencies = {
    **document_dependencies,
    **auth_dependencies,
    **event_dependencies,
    "suggestion_repository": Provide(provide_suggestion_repository, sync_to_thread=False),
    "suggestion_service": Provide(provide_suggestion_service, sync_to_thread=False),
    "submission": Provide(provide_submission, sync_to_thread=False),
    "suggestion_query": Provide(provide_suggestion_list_query, sync_to_thread=False),
}
