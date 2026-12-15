"""Per-procedure category codes: replace the codes one page of a procedure states."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete

from app.features.discovery.repositories.base import SessionRepository
from app.models.discovery import DiscoveryProcedureCategory


class ProcedureCategoryRepository(SessionRepository):
    """Read and write the category codes each page of a procedure states."""

    def replace_page_codes(
        self,
        *,
        catalogue_service_id: UUID,
        artifact_id: UUID,
        codes: Sequence[str],
        extractor_version: str,
    ) -> None:
        """Make ``codes`` the codes of ``artifact_id`` under ``catalogue_service_id``; an empty sequence clears them."""
        self._session.execute(
            delete(DiscoveryProcedureCategory).where(
                DiscoveryProcedureCategory.catalogue_service_id == catalogue_service_id,
                DiscoveryProcedureCategory.artifact_id == artifact_id,
            )
        )
        self._session.add_all(
            DiscoveryProcedureCategory(
                catalogue_service_id=catalogue_service_id,
                artifact_id=artifact_id,
                category_code=code,
                extractor_version=extractor_version,
            )
            for code in codes
        )
        self._session.flush()
