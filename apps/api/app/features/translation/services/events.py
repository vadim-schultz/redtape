"""The translation-stored event: a small subscriber list that later chapters extend, with no-op defaults."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.features.translation.domain.events import StoredSubscriber
from app.features.translation.domain.translation_payload import TranslationPayload
from app.shared.object_store import ObjectStoreError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _StoredTranslation:
    """One stored translation: the candidate, the locale and the payload that every subscriber receives."""

    candidate_id: UUID
    locale: str
    payload: TranslationPayload


class TranslationStoredEvents:
    """Tell every subscriber that a translation was stored, each in its own savepoint.

    A subscriber failure other than an object-store error is logged and rolled back to its savepoint, and the other
    subscribers still run. An object-store error propagates after its savepoint rolls back (D-24): the caller fails
    the request, so no stored translation and no stale search row survive.
    """

    def __init__(self, session: Session, subscribers: Sequence[StoredSubscriber] = ()) -> None:
        """Bind the event to ``session`` and its ``subscribers`` (none by default)."""
        self._session = session
        self._subscribers = tuple(subscribers)

    def publish(self, candidate_id: UUID, locale: str, payload: TranslationPayload) -> None:
        """Call every subscriber once with the stored translation."""
        stored = _StoredTranslation(candidate_id, locale, payload)
        for subscriber in self._subscribers:
            self._call(subscriber, stored)

    def _call(self, subscriber: StoredSubscriber, stored: _StoredTranslation) -> None:
        try:
            with self._session.begin_nested():
                subscriber(stored.candidate_id, stored.locale, stored.payload)
        except ObjectStoreError:
            raise
        except Exception:
            logger.exception("translation-stored subscriber failed for %s %s", stored.candidate_id, stored.locale)
