"""The description of a candidate: its best mention, the bundle key of that mention and the candidate's bundle pointer (D4, S6b)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import Row, select

from app.features.candidates.domain.roles import role_rank_column
from app.features.discovery.domain.excerpt_bundle import mention_key
from app.features.discovery.repositories.base import SessionRepository
from app.models.discovery import CatalogueService
from app.models.discovery import DiscoveryCandidateMention as Mention
from app.models.discovery import DiscoveryDocumentCandidate as Candidate
from app.shared.static_content import StaticContentPointer


class DescriptionRow(NamedTuple):
    """The best mention of one candidate with its excerpt, its procedure's title and the procedure's page and URL.

    ``source_url`` is the procedure's portal URL as stored, so it may be missing or not a web link.
    """

    candidate_id: UUID
    catalogue_service_id: UUID
    excerpt: str
    procedure_title_i18n: dict[str, str]
    source_url: str | None


class MentionRef(NamedTuple):
    """The best mention of one candidate, named by its bundle key; the excerpt text is read from the bundle."""

    candidate_id: UUID
    catalogue_service_id: UUID
    key: str
    procedure_title_i18n: dict[str, str]
    source_url: str | None


_BEST_FIRST = (Mention.candidate_id, role_rank_column(), Mention.created_at.asc(), Mention.id.asc())
"""The order that puts the best mention of each candidate first: role, then age, then id (D4)."""


class DescriptionRepository(SessionRepository):
    """Pick one mention per candidate, for a page of ids only."""

    def best_mentions(self, candidate_ids: Sequence[UUID]) -> dict[UUID, MentionRef]:
        """Return the best mention of each id, named by its bundle key; ids without a mention are absent."""
        if not candidate_ids:
            return {}
        stmt = (
            select(
                Mention.candidate_id,
                Mention.catalogue_service_id,
                Mention.role,
                Mention.source_field,
                CatalogueService.title_i18n,
                CatalogueService.portal_url,
            )
            .join(CatalogueService, CatalogueService.id == Mention.catalogue_service_id)
            .where(Mention.candidate_id.in_(candidate_ids))
            .distinct(Mention.candidate_id)
            .order_by(*_BEST_FIRST)
        )
        refs = [
            MentionRef(
                candidate_id=row.candidate_id,
                catalogue_service_id=row.catalogue_service_id,
                key=mention_key(row.catalogue_service_id, row.role, row.source_field),
                procedure_title_i18n=row.title_i18n,
                source_url=row.portal_url,
            )
            for row in self._session.execute(stmt).all()
        ]
        return {ref.candidate_id: ref for ref in refs}

    def bundle_pointers(self, candidate_ids: Sequence[UUID]) -> dict[UUID, StaticContentPointer | None]:
        """Return the excerpt bundle pointer of each id; a candidate with no bundle yet maps to ``None``."""
        if not candidate_ids:
            return {}
        stmt = select(
            Candidate.id,
            Candidate.excerpt_bundle_storage_key,
            Candidate.excerpt_bundle_sha256,
            Candidate.excerpt_bundle_size_bytes,
        ).where(Candidate.id.in_(candidate_ids))
        return {row.id: _pointer(row) for row in self._session.execute(stmt).all()}

    def best_descriptions(self, candidate_ids: Sequence[UUID]) -> dict[UUID, DescriptionRow]:
        """Return the best mention of each id with the excerpt its row holds; kept for the translation source only.

        The card reads take the excerpt from the bundle through :meth:`best_mentions`. This read still takes it from the
        row, until the translation source reads the bundle too.
        """
        if not candidate_ids:
            return {}
        stmt = (
            select(
                Mention.candidate_id,
                Mention.catalogue_service_id,
                Mention.excerpt,
                CatalogueService.title_i18n,
                CatalogueService.portal_url,
            )
            .join(CatalogueService, CatalogueService.id == Mention.catalogue_service_id)
            .where(Mention.candidate_id.in_(candidate_ids))
            .distinct(Mention.candidate_id)
            .order_by(*_BEST_FIRST)
        )
        rows = (DescriptionRow(*row) for row in self._session.execute(stmt).all())
        return {row.candidate_id: row for row in rows}


def _pointer(row: Row[tuple[UUID, str | None, str | None, int | None]]) -> StaticContentPointer | None:
    """Return the bundle pointer of a candidate row, or ``None`` when the candidate has no bundle yet."""
    if row.excerpt_bundle_storage_key is None or row.excerpt_bundle_sha256 is None:
        return None
    if row.excerpt_bundle_size_bytes is None:
        return None
    return StaticContentPointer(
        storage_key=row.excerpt_bundle_storage_key,
        content_sha256=row.excerpt_bundle_sha256,
        size_bytes=row.excerpt_bundle_size_bytes,
    )
