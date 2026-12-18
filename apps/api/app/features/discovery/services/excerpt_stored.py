"""The excerpts that a candidate's rows already hold, keyed as its excerpt bundle keys them (S6)."""

from __future__ import annotations

from uuid import UUID

from app.features.discovery.domain.excerpt_bundle import BundleText, edge_key, mention_key
from app.features.discovery.repositories import DiscoveryRepository


def stored_texts(repository: DiscoveryRepository, candidate_id: UUID | None) -> dict[str, BundleText]:
    """Return the excerpts of the mentions and edges of ``candidate_id``; a new candidate has none."""
    if candidate_id is None:
        return {}
    return {**_mention_texts(repository, candidate_id), **_edge_texts(repository, candidate_id)}


def _mention_texts(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpt of each mention of ``candidate_id``, keyed by its mention key."""
    return {
        mention_key(row.mention.catalogue_service_id, row.mention.role, row.mention.source_field): BundleText(
            row.mention.excerpt, row.mention.condition
        )
        for row in repository.list_candidate_mentions(candidate_id)
    }


def _edge_texts(repository: DiscoveryRepository, candidate_id: UUID) -> dict[str, BundleText]:
    """Return the excerpt of each edge that ``candidate_id`` has at either end, keyed by its edge key."""
    return {
        edge_key(
            row.edge.parent_candidate_id, row.edge.required_candidate_id, row.edge.catalogue_service_id
        ): BundleText(row.edge.excerpt, row.edge.condition)
        for row in repository.list_candidate_edges(candidate_id)
    }
