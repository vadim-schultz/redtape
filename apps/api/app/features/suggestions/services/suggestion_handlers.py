"""Wire one dispatch per suggestion kind from the shared handler dependencies."""

from __future__ import annotations

from app.features.suggestions.services.kind_dispatch import Dispatch, HandlerDeps, KindDispatch
from app.features.suggestions.services.new_document_handler import NewDocumentHandler
from app.features.suggestions.services.new_requirement_handler import NewRequirementHandler
from app.models.suggestion import SuggestionKind

KIND_HANDLERS: dict[SuggestionKind, type[NewDocumentHandler] | type[NewRequirementHandler]] = {
    SuggestionKind.NEW_DOCUMENT: NewDocumentHandler,
    SuggestionKind.NEW_REQUIREMENT: NewRequirementHandler,
}


def build_dispatch(deps: HandlerDeps) -> dict[SuggestionKind, Dispatch]:
    """One dispatch per kind. Wired by hand: each kind keeps its own payload type, which a loop over `KIND_HANDLERS` would erase."""
    return {
        SuggestionKind.NEW_DOCUMENT: KindDispatch(NewDocumentHandler(deps)),
        SuggestionKind.NEW_REQUIREMENT: KindDispatch(NewRequirementHandler(deps)),
    }
