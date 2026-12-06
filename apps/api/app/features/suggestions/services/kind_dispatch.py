"""Per-kind dispatch contract: the handler protocols, the dependencies they receive, and payload narrowing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar
from uuid import UUID

from app.features.documents.services.promotion import PromotionPort
from app.features.suggestions.domain.suggestion_errors import PayloadKindMismatchError
from app.features.suggestions.domain.suggestion_results import Conflict
from app.features.suggestions.repository import SuggestionRepository
from app.features.taxonomy.service import TaxonomyService
from app.models.suggestion import Suggestion
from app.schema.suggestion.payload import NewDocumentPayload, NewRequirementPayload

SuggestionPayload = NewDocumentPayload | NewRequirementPayload


PayloadT = TypeVar("PayloadT", bound=NewDocumentPayload | NewRequirementPayload)


@dataclass(frozen=True)
class HandlerDeps:
    """What the per-kind handlers read from the rest of the app; each handler takes what it needs."""

    documents: PromotionPort
    taxonomy: TaxonomyService
    suggestions: SuggestionRepository


class KindHandler(Protocol[PayloadT]):
    """Per-kind behaviour for one payload type; `KindDispatch` adapts it to the payload union."""

    @property
    def payload_type(self) -> type[PayloadT]:
        """The payload class this handler accepts."""
        ...

    def validate(self, payload: PayloadT, *, jurisdiction_id: UUID) -> None:
        """Raise when the payload does not fit the jurisdiction or the catalogue."""
        ...

    def normalized_url(self, payload: PayloadT) -> str | None:
        """Return the normalized URL the suggestion is deduplicated on, if it has one."""
        ...

    def conflicts(self, payload: PayloadT, *, jurisdiction_id: UUID) -> list[Conflict]:
        """Catalogue entities and pending suggestions this payload would duplicate."""
        ...

    def promote(self, suggestion: Suggestion) -> UUID:
        """Create the catalogue entity for an approved suggestion and return its id."""
        ...


class Dispatch(Protocol):
    """Per-kind behaviour over the whole payload union, as `SuggestionService` sees it."""

    def validate(self, payload: SuggestionPayload, *, jurisdiction_id: UUID) -> None:
        """Raise when the payload does not fit the jurisdiction or the catalogue."""
        ...

    def normalized_url(self, payload: SuggestionPayload) -> str | None:
        """Return the normalized URL the suggestion is deduplicated on, if it has one."""
        ...

    def conflicts(self, payload: SuggestionPayload, *, jurisdiction_id: UUID) -> list[Conflict]:
        """Catalogue entities and pending suggestions this payload would duplicate."""
        ...

    def promote(self, suggestion: Suggestion) -> UUID:
        """Create the catalogue entity for an approved suggestion and return its id."""
        ...


class KindDispatch(Generic[PayloadT]):
    """The one place the payload union is narrowed: check the kind once, then forward to the handler."""

    def __init__(self, handler: KindHandler[PayloadT]) -> None:
        """Wrap one typed handler; the dispatch narrows incoming payloads to its payload type."""
        self._handler = handler

    def validate(self, payload: SuggestionPayload, *, jurisdiction_id: UUID) -> None:
        """Narrow the payload and validate it."""
        self._handler.validate(self._narrow(payload), jurisdiction_id=jurisdiction_id)

    def normalized_url(self, payload: SuggestionPayload) -> str | None:
        """Narrow the payload and derive its normalized URL."""
        return self._handler.normalized_url(self._narrow(payload))

    def conflicts(self, payload: SuggestionPayload, *, jurisdiction_id: UUID) -> list[Conflict]:
        """Narrow the payload and look up its duplicates."""
        return self._handler.conflicts(self._narrow(payload), jurisdiction_id=jurisdiction_id)

    def promote(self, suggestion: Suggestion) -> UUID:
        """Promote the stored suggestion; its payload is re-read by the handler."""
        return self._handler.promote(suggestion)

    def _narrow(self, payload: SuggestionPayload) -> PayloadT:
        if not isinstance(payload, self._handler.payload_type):
            raise PayloadKindMismatchError(f"payload {type(payload).__name__} does not match this kind")
        return payload
