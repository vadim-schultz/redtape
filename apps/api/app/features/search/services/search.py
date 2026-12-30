"""Keep ``candidate_search_text`` current and queue the embedding work its changes need."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, required_excerpts
from app.features.search.domain.results import RefreshResult, RefreshStatus, RefreshTotals
from app.features.search.domain.text import BuiltText, MentionExcerpt, build, build_translated
from app.features.search.repositories.search import SearchTextRepository
from app.features.search.services.enqueue import EmbeddingEnqueuer, EnqueueOutcome
from app.features.translation.domain.translation_payload import TranslationPayload
from app.models.search import CANONICAL_LOCALE
from app.shared.object_store import ObjectStore
from app.shared.object_store.provider import require_store
from app.shared.static_content import StaticContentStore

SEARCH_TEXT_KIND: Final = "search"
"""Kind segment of a search text key: ``search/v1/{candidate}/{locale}/{sha256}.json``."""


class SearchTextService:
    """Rebuild the canonical text of a candidate; write it and enqueue an embedding only when its hash changed."""

    def __init__(
        self, repository: SearchTextRepository, enqueuer: EmbeddingEnqueuer, object_store: ObjectStore
    ) -> None:
        """Bind the service to the text ``repository``, the task ``enqueuer`` and the ``object_store``."""
        self._repo = repository
        self._enqueuer = enqueuer
        self._object_store = object_store
        self._blobs = StaticContentStore(object_store)
        self._excerpts = ExcerptBundleReader(object_store)

    @property
    def object_store(self) -> ObjectStore:
        """Return the object store the service writes search text through."""
        return self._object_store

    @classmethod
    def for_session(cls, session: Session, object_store: ObjectStore | None) -> SearchTextService:
        """Build the service over ``session`` and ``object_store`` for the configured embedding model.

        Raises :class:`ObjectStoreUnavailableError` for a ``None`` store, so the search never reads a store the app does not serve.
        """
        return cls(
            SearchTextRepository(session),
            EmbeddingEnqueuer(session, settings.embedding_model),
            require_store(object_store),
        )

    def refresh(self, candidate_id: UUID) -> RefreshResult:
        """Refresh the canonical-locale text of one candidate in the caller's transaction."""
        titles = self._repo.candidate_titles(candidate_id) or {}
        built = build(titles, self._mention_excerpts(candidate_id), CANONICAL_LOCALE)
        if built is None:
            return RefreshResult(RefreshStatus.SKIPPED_EMPTY)
        if not self._write(candidate_id, built):
            return RefreshResult(RefreshStatus.UNCHANGED)
        return self._queue(candidate_id, built, RefreshStatus.WRITTEN)

    def refresh_locale(self, candidate_id: UUID, locale: str, payload: TranslationPayload) -> RefreshResult:
        """Refresh the ``locale`` text of one candidate from its stored translation, in the caller's transaction.

        Unlike :meth:`refresh`, an unchanged text still reaches the enqueuer: it decides from the stored embedding,
        so a locale that was pruned and enabled again is queued by a backfill. Raises
        :class:`UnsupportedSearchLocaleError` for a locale that has no translated text.
        """
        built = build_translated(locale, payload.title, payload.description)
        if built is None:
            return RefreshResult(RefreshStatus.SKIPPED_EMPTY)
        written = self._write(candidate_id, built)
        return self._queue(candidate_id, built, RefreshStatus.WRITTEN if written else RefreshStatus.UNCHANGED)

    def _mention_excerpts(self, candidate_id: UUID) -> list[MentionExcerpt]:
        """Return the excerpt of each mention, read from its bundle, with the score that ranks it.

        A bundle that cannot be read raises, so the row keeps its previous text and hash (D-22).
        """
        mentions = self._repo.mention_bundles(candidate_id)
        texts = required_excerpts(self._excerpts, [mention.bundled for mention in mentions])
        return [MentionExcerpt(mention.id, text, mention.score) for mention, text in zip(mentions, texts, strict=True)]

    def _write(self, candidate_id: UUID, built: BuiltText) -> bool:
        """Put the blob, then write the row, when the stored hash differs; return whether the row changed.

        A refused put raises before the row is touched, so the row keeps its previous pointer and tsvectors.
        """
        if self._repo.stored_hash(candidate_id, built.locale) == built.content_hash:
            return False
        pointer = self._blobs.put_json(SEARCH_TEXT_KIND, f"{candidate_id}/{built.locale}", {"text": built.text})
        return self._repo.upsert_search_text(candidate_id, built, pointer)

    def _queue(self, candidate_id: UUID, built: BuiltText, status: RefreshStatus) -> RefreshResult:
        outcome = self._enqueuer.enqueue(candidate_id, built)
        return RefreshResult(status, enqueued=outcome is EnqueueOutcome.QUEUED)

    def refresh_many(self, candidate_ids: Iterable[UUID]) -> RefreshTotals:
        """Refresh every candidate and total the outcomes."""
        totals = RefreshTotals()
        for candidate_id in candidate_ids:
            totals.add(self.refresh(candidate_id))
        return totals
