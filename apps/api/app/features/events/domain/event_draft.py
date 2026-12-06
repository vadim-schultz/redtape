"""Frozen draft of one suggestion event, built by the caller before the log stores it."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.suggestion_event import EventType

__all__ = ["SuggestionEventDraft"]


class SuggestionEventDraft(BaseModel):
    """What happened to a suggestion, as the caller describes it before the log appends it."""

    model_config = ConfigDict(frozen=True)

    suggestion_id: UUID
    event_type: EventType
    data: Mapping[str, str | int] = Field(default_factory=dict)
    actor_user_id: UUID | None = None
    actor_api_key_id: UUID | None = None
