"""The translation-stored subscriber type: the callable that hears each stored translation."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from app.features.translation.domain.translation_payload import TranslationPayload

StoredSubscriber = Callable[[UUID, str, TranslationPayload], None]
"""``on_translation_stored(candidate_id, locale, payload)``: the payload is the in-memory result, never re-read from storage."""
