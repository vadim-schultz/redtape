"""The search side of the translation-stored event: a translation becomes searchable as soon as it is stored."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.features.search.services.search import SearchTextService
from app.features.translation.domain.events import StoredSubscriber
from app.features.translation.domain.translation_payload import TranslationPayload
from app.shared.object_store import ObjectStore


def refresh_search_text_on_stored(session: Session, object_store: ObjectStore | None) -> StoredSubscriber:
    """Return the subscriber that refreshes the search text of the stored locale in the event's transaction.

    The service is built inside each event. A refused put raises the store error before the search row changes, so the
    row keeps its previous text and hash (D-22). The event publisher, not this subscriber, decides what that failure
    means for the completion.
    """

    def on_translation_stored(candidate_id: UUID, locale: str, payload: TranslationPayload) -> None:
        SearchTextService.for_session(session, object_store).refresh_locale(candidate_id, locale, payload)

    return on_translation_stored
