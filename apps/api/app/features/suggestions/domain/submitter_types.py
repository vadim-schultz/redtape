"""The submitter contract: the actor an event records, and the protocol every submitter implements."""

from __future__ import annotations

from typing import NamedTuple, Protocol
from uuid import UUID

from app.features.suggestions.repository import SuggestionRepository
from app.models.suggestion import Suggestion, SuggestionSource


class EventActor(NamedTuple):
    """The actor columns of a suggestion event: at most one of the two is set."""

    user_id: UUID | None
    api_key_id: UUID | None


class Submitter(Protocol):
    """The submitter contract `SuggestionService` depends on instead of a kind switch."""

    @property
    def source_type(self) -> SuggestionSource:
        """How the stored suggestion is labelled."""
        ...

    def row_fields(self) -> dict[str, UUID]:
        """Return the submitter column of a new suggestion row, keyed by column name."""
        ...

    def find_replay(self, repo: SuggestionRepository, idempotency_key: str | None) -> Suggestion | None:
        """Return the suggestion an earlier submission with this key created, if this submitter may replay."""
        ...

    def check_source_url(self, source_url: str | None) -> None:
        """Raise when the submitter must supply a source URL and did not."""
        ...

    def stored_idempotency_key(self, idempotency_key: str | None) -> str | None:
        """Return the idempotency key to persist on the row, or None when keys are not kept."""
        ...

    def event_actor(self) -> EventActor:
        """Return the actor to record on the submitted event."""
        ...
