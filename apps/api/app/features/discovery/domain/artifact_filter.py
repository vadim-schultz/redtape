"""Artifact listing filters: the catalogue row, kind and source host a listing is narrowed to."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ColumnElement, ColumnExpressionArgument, func

from app.models.discovery import DiscoveryArtifact, DiscoveryArtifactKind

_URL_HOST = r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/?#:]+)"


def url_host(column: ColumnExpressionArgument[str]) -> ColumnElement[str]:
    """Return the lower-case host of the URL in ``column``, the expression ``host`` filters compare."""
    return func.lower(func.substring(column, _URL_HOST))


@dataclass(frozen=True, slots=True)
class ArtifactFilter:
    """Optional catalogue row, kind and source host an artifact listing is narrowed to."""

    catalogue_service_id: UUID | None = None
    kind: DiscoveryArtifactKind | None = None
    host: str | None = None

    def conditions(self) -> list[ColumnElement[bool]]:
        """Return the where-clauses of the filters that are set."""
        pairs = (
            (DiscoveryArtifact.catalogue_service_id, self.catalogue_service_id),
            (DiscoveryArtifact.kind, self.kind),
            (url_host(DiscoveryArtifact.source_url), self.host and self.host.lower()),
        )
        return [column == value for column, value in pairs if value is not None]
