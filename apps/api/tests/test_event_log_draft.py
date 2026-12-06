"""The frozen draft that carries one suggestion event into the event log."""

from __future__ import annotations

import uuid

import pytest
from app.features.events.domain.event_draft import SuggestionEventDraft
from app.features.events.repository import EventLogRepository
from app.features.events.service import EventLogService
from app.models.api_key import ApiKey
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from app.models.suggestion import Suggestion, SuggestionKind, SuggestionSource, SuggestionStatus
from app.models.suggestion_event import CK_ACTOR_EXCLUSIVE, EventType
from app.models.user import AppUser
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@pytest.fixture
def jurisdiction(db_session: Session) -> Jurisdiction:
    row = Jurisdiction(kind=JurisdictionKind.COUNTRY, name_i18n={"en": "Testland"}, code=f"T{uuid.uuid4().hex[:8]}")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def submitter(db_session: Session) -> AppUser:
    row = AppUser(id=uuid.uuid4(), email=f"{uuid.uuid4().hex}@example.com")
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def api_key(db_session: Session) -> ApiKey:
    row = ApiKey(name="crawler", key_hash=uuid.uuid4().hex, key_prefix=uuid.uuid4().hex[:8])
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def pending_suggestion(db_session: Session, jurisdiction: Jurisdiction, submitter: AppUser) -> Suggestion:
    row = Suggestion(
        kind=SuggestionKind.NEW_DOCUMENT,
        status=SuggestionStatus.PENDING,
        source_type=SuggestionSource.HUMAN,
        jurisdiction_id=jurisdiction.id,
        submitted_by_user_id=submitter.id,
        payload={"title_i18n": {"en": "Residency permit"}, "official_url": "https://example.gov/residency"},
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture
def service(db_session: Session) -> EventLogService:
    return EventLogService(EventLogRepository(db_session))


def test_record_appends_the_event_the_draft_describes(
    service: EventLogService, pending_suggestion: Suggestion, submitter: AppUser
) -> None:
    draft = SuggestionEventDraft(
        suggestion_id=pending_suggestion.id,
        event_type=EventType.VOTED,
        data={"value": 1},
        actor_user_id=submitter.id,
    )

    service.record(draft)

    events = service.list_for(pending_suggestion.id)
    assert len(events) == 1
    assert events[0].event_type == EventType.VOTED
    assert events[0].data == {"value": 1}
    assert events[0].actor_user_id == submitter.id
    assert events[0].actor_api_key_id is None


def test_record_rejects_two_actors_and_keeps_no_row(
    db_session: Session,
    service: EventLogService,
    pending_suggestion: Suggestion,
    submitter: AppUser,
    api_key: ApiKey,
) -> None:
    draft = SuggestionEventDraft(
        suggestion_id=pending_suggestion.id,
        event_type=EventType.VOTED,
        data={"value": 1},
        actor_user_id=submitter.id,
        actor_api_key_id=api_key.id,
    )

    with pytest.raises(IntegrityError, match=CK_ACTOR_EXCLUSIVE):
        with db_session.begin_nested():
            service.record(draft)

    assert service.list_for(pending_suggestion.id) == []
