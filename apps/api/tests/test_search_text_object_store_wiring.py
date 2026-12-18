"""The search text service holds the metered object store it is given, and refuses to run without one."""

from __future__ import annotations

import pytest
from app.features.search.services.search import SearchTextService
from app.shared.object_store import InMemoryObjectStore, ObjectStoreUnavailableError
from sqlalchemy.orm import Session


def test_search_text_service_holds_the_object_store_it_is_given(
    db_session: Session, in_memory_object_store: InMemoryObjectStore
) -> None:
    service = SearchTextService.for_session(db_session, in_memory_object_store)

    assert service.object_store is in_memory_object_store


def test_search_text_service_without_store_raises_unavailable(db_session: Session) -> None:
    with pytest.raises(ObjectStoreUnavailableError):
        SearchTextService.for_session(db_session, None)
