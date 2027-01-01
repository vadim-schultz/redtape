"""Declare the pointer columns whose storage keys the static content sweep and backup read."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from app.models.discovery import CatalogueService, DiscoveryArtifact, DiscoveryClaim, DiscoveryDocumentCandidate
from app.models.document import Document, DocumentRequirement
from app.models.resolution import ResolutionDecision
from app.models.search import CandidateSearchText, DocumentSearchText
from app.models.snapshot_translation import SnapshotTranslation
from app.models.translation import CandidateTranslation
from app.shared.static_content.sweep import STATIC_KIND_PREFIXES, SweepConfigurationError
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement


@dataclass(frozen=True, slots=True)
class PointerSource:
    """One source of static keys: the prefix its keys carry, the SQL expression that reads them, and refetchability.

    ``storage_key`` is a column expression. A JSON source is one too, such as a key read out of a JSONB column.
    """

    name: str
    prefix: str
    storage_key: InstrumentedAttribute[str | None] | ColumnElement[str | None]
    refetchable: bool


POINTER_SOURCES: Final[tuple[PointerSource, ...]] = (
    PointerSource("candidate_translation", "translations/", CandidateTranslation.storage_key, refetchable=True),
    PointerSource("snapshot_translation", "translations/", SnapshotTranslation.storage_key, refetchable=True),
    PointerSource("discovery_artifact", "discovery/", DiscoveryArtifact.storage_key, refetchable=False),
    PointerSource(
        "catalogue_raw_payload",
        "catalogue-payload/",
        CatalogueService.raw_payload_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "catalogue_description",
        "catalogue-description/",
        CatalogueService.description_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "discovery_claim_payload",
        "claim-metadata/",
        DiscoveryClaim.payload_pointer["storage_key"].as_string(),
        refetchable=False,
    ),
    PointerSource(
        "document_description",
        "document-description/",
        Document.description_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "document_requirement_notes",
        "document-notes/",
        DocumentRequirement.notes_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "resolution_decision",
        "resolution/",
        ResolutionDecision.storage_key,
        refetchable=False,
    ),
    PointerSource(
        "candidate_search_text",
        "search/",
        CandidateSearchText.text_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "document_search_text",
        "search/",
        DocumentSearchText.text_storage_key,
        refetchable=False,
    ),
    PointerSource(
        "discovery_document_candidate",
        "excerpt-bundle/",
        DiscoveryDocumentCandidate.excerpt_bundle_storage_key,
        refetchable=False,
    ),
)
"""Every pointer column that holds a storage key today. Each source declares the prefix that its keys carry."""


def require_every_prefix_has_a_source(sources: Sequence[PointerSource]) -> None:
    """Raise :class:`SweepConfigurationError` that names each static prefix that no source of ``sources`` declares."""
    declared = {source.prefix for source in sources}
    missing = [prefix for prefix in STATIC_KIND_PREFIXES if prefix not in declared]
    if missing:
        raise SweepConfigurationError(f"static prefixes with no pointer source: {', '.join(missing)}")
