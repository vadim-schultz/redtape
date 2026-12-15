"""Reads and writes of the translation index and its summary counts."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, distinct, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.features.discovery.repositories.base import SessionRepository
from app.features.search.repositories.leased_queue import ready_clause
from app.features.translation.domain.translation_index import IndexedObject, IndexState, QueueCounts
from app.features.translation.domain.translation_payload import StoredObject, TranslationPayload
from app.models.discovery import DiscoveryArtifact, DiscoveryArtifactKind
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.models.document import Document
from app.models.search import WorkTaskStatus
from app.models.translation import CandidateTranslation, EvidenceTranslation, TranslationSource, TranslationTask
from app.schema.translation.machine import TranslationLocaleSummary
from app.shared.locale import DEFAULT_LOCALE
from app.shared.queue_stats import age_seconds, finished_recently, oldest_ready


def write_card_text(row: CandidateTranslation, payload: TranslationPayload) -> None:
    """Set the title and description columns of ``row`` to the translated text of ``payload``."""
    row.title, row.description = payload.title, payload.description


class EvidenceTranslationRepository(SessionRepository):
    """Read the stored translations of German evidence texts, keyed by the SHA-256 of the text and the locale."""

    def stored_locales(self, keys: Sequence[str], locales: Sequence[str]) -> set[tuple[str, str]]:
        """Return the ``(text_sha256, locale)`` pairs of ``keys`` that have a stored translation in ``locales``."""
        row = EvidenceTranslation
        stmt = select(row.text_sha256, row.locale).where(row.text_sha256.in_(keys), row.locale.in_(locales))
        return {(r.text_sha256, r.locale) for r in self._session.execute(stmt)}

    def upsert(self, text_sha256: str, locale: str, text: str) -> None:
        """Set the stored translation of the German text ``text_sha256`` in ``locale`` to ``text``."""
        insert = pg_insert(EvidenceTranslation).values(text_sha256=text_sha256, locale=locale, text=text)
        upsert = insert.on_conflict_do_update(
            index_elements=[EvidenceTranslation.text_sha256, EvidenceTranslation.locale],
            set_={"text": insert.excluded.text, "updated_at": func.now()},
        )
        self._session.execute(upsert)


class TranslationRepository(SessionRepository):
    """Read the index rows of translations, write them and count them."""

    def index_states(self, candidate_ids: Sequence[UUID], locales: Sequence[str]) -> dict[tuple[UUID, str], IndexState]:
        """Return the hash and provenance of every stored translation of ``candidate_ids`` in ``locales``."""
        row = CandidateTranslation
        stmt = select(row.candidate_id, row.locale, row.source_hash, row.source).where(
            row.candidate_id.in_(candidate_ids), row.locale.in_(locales)
        )
        return {(r.candidate_id, r.locale): IndexState(r.source_hash, r.source) for r in self._session.execute(stmt)}

    def indexed_after(self, locale: str, after: UUID | None, limit: int) -> list[IndexedObject]:
        """Return up to ``limit`` stored translations of ``locale`` with a candidate id after ``after``, ascending."""
        row = CandidateTranslation
        stmt = select(row.candidate_id, row.storage_key).where(row.locale == locale).order_by(row.candidate_id)
        if after is not None:
            stmt = stmt.where(row.candidate_id > after)
        return [IndexedObject(*found) for found in self._session.execute(stmt.limit(limit))]

    def card_text_gap(self, after: tuple[UUID, str] | None, limit: int) -> list[tuple[UUID, str]]:
        """Return up to ``limit`` ``(candidate, locale)`` keys of index rows without card text, after ``after``."""
        row = CandidateTranslation
        stmt = select(row.candidate_id, row.locale).where(row.title.is_(None))
        if after is not None:
            after_candidate, after_locale = after
            stmt = stmt.where(
                or_(
                    row.candidate_id > after_candidate,
                    and_(row.candidate_id == after_candidate, row.locale > after_locale),
                )
            )
        stmt = stmt.order_by(row.candidate_id, row.locale).limit(limit)
        return [(found.candidate_id, found.locale) for found in self._session.execute(stmt)]

    def share_lock_subject_of(self, task_id: UUID) -> None:
        """Hold a share lock on the candidate and on the document of ``task_id`` until the transaction ends.

        A rewrite of the German title or summary waits for it, so no change slips in between the hash check and the
        stored text. The task names one of the two, so the other lock matches no row. Callers take it before the task
        lock, the order every writer uses (candidate, then document, then task).
        """
        self._session.flush()
        candidate = select(TranslationTask.candidate_id).where(TranslationTask.id == task_id).scalar_subquery()
        document = select(TranslationTask.document_id).where(TranslationTask.id == task_id).scalar_subquery()
        self._session.execute(select(Candidate.id).where(Candidate.id == candidate).with_for_update(read=True))
        self._session.execute(select(Document.id).where(Document.id == document).with_for_update(read=True))

    def locked_row(self, candidate_id: UUID, locale: str) -> CandidateTranslation | None:
        """Return the index row of ``(candidate, locale)`` and lock it, or ``None`` when there is none."""
        stmt = (
            select(CandidateTranslation)
            .where(CandidateTranslation.candidate_id == candidate_id, CandidateTranslation.locale == locale)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self._session.scalars(stmt).first()

    def upsert_row(
        self,
        candidate_id: UUID,
        payload: TranslationPayload,
        stored: StoredObject,
        existing: CandidateTranslation | None,
    ) -> None:
        """Point the index row of ``(candidate, locale)`` at ``stored``, copy its card text, create it when absent."""
        row = existing or CandidateTranslation(candidate_id=candidate_id, locale=payload.locale)
        row.source_hash, row.source = payload.source_hash, TranslationSource.MT
        row.engine, row.model = payload.engine, payload.model
        row.storage_key, row.content_sha256, row.size_bytes = stored.key, stored.content_sha256, stored.size_bytes
        write_card_text(row, payload)
        self._session.add(row)
        self._session.flush()

    def summary(self, locales: Sequence[str], now: datetime) -> list[TranslationLocaleSummary]:
        """Count the queue and the store of every locale in ``locales``, in that order."""
        queue, translated, stale = self._queue_counts(now), self._translated_counts(), self._stale_counts()
        return [
            TranslationLocaleSummary(
                locale=locale,
                stale=stale.get(locale, 0),
                translated=translated.get(locale, 0),
                **queue.get(locale, QueueCounts())._asdict(),
            )
            for locale in locales
        ]

    def german_candidate_count(self) -> int:
        """Count the candidates with a non-blank German title, the card source every translation starts from."""
        german_title = Candidate.title_i18n[DEFAULT_LOCALE].as_string()
        stmt = select(func.count()).select_from(Candidate).where(german_title.regexp_match(r"\S"))
        return int(self._session.scalar(stmt) or 0)

    def snapshot_page_count(self) -> int:
        """Count the procedure pages with an HTML snapshot: the pages a snapshot translation can be made from."""
        stmt = select(func.count(distinct(DiscoveryArtifact.catalogue_service_id))).where(
            DiscoveryArtifact.kind == DiscoveryArtifactKind.HTML_SNAPSHOT
        )
        return int(self._session.scalar(stmt) or 0)

    def _queue_counts(self, now: datetime) -> dict[str, QueueCounts]:
        task = TranslationTask
        ready = ready_clause(task, now)
        stmt = select(
            task.locale,
            func.count().filter(*ready),
            func.count().filter(task.status == WorkTaskStatus.CLAIMED),
            func.count().filter(task.status == WorkTaskStatus.FAILED),
            oldest_ready(task.created_at, ready),
            finished_recently(task.status == WorkTaskStatus.COMPLETED, task.updated_at, now),
            finished_recently(task.status == WorkTaskStatus.FAILED, task.updated_at, now),
        ).group_by(task.locale)
        return {
            locale: QueueCounts(ready_count, claimed, failed, age_seconds(oldest, now), done, broke)
            for locale, ready_count, claimed, failed, oldest, done, broke in self._session.execute(stmt)
        }

    def _translated_counts(self) -> dict[str, int]:
        stmt = select(CandidateTranslation.locale, func.count()).group_by(CandidateTranslation.locale)
        return dict(self._session.execute(stmt).tuples().all())

    def _stale_counts(self) -> dict[str, int]:
        """Count stored translations that an open task is replacing with a newer German unit, by locale."""
        row, task = CandidateTranslation, TranslationTask
        replacing = (
            (task.candidate_id == row.candidate_id)
            & (task.locale == row.locale)
            & task.status.in_((WorkTaskStatus.PENDING, WorkTaskStatus.CLAIMED))
            & (task.source_hash != row.source_hash)
        )
        stmt = select(row.locale, func.count()).join(task, replacing).group_by(row.locale)
        return dict(self._session.execute(stmt).tuples().all())
