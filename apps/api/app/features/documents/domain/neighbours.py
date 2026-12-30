"""Requirement neighbours of a document: candidate edges lifted to the documents at their far ends."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.features.discovery.domain.excerpt_bundle import BundledMention, BundleText
from app.models.discovery import DiscoveryEdgeBasis


@dataclass(frozen=True, slots=True)
class LiftedEdge:
    """One candidate edge of one side of a document, seen from the document at its far end."""

    far_document_id: UUID
    edge_id: UUID
    created_at: datetime
    excerpt: str
    condition: str | None
    is_optional: bool | None
    basis: DiscoveryEdgeBasis
    procedure_title_i18n: dict[str, str]


@dataclass(frozen=True, slots=True)
class LiftedEdgeRef:
    """A lifted edge before its excerpt is read: the excerpt sits in the bundle slot ``bundled``."""

    far_document_id: UUID
    edge_id: UUID
    created_at: datetime
    is_optional: bool | None
    basis: DiscoveryEdgeBasis
    procedure_title_i18n: dict[str, str]
    bundled: BundledMention

    def lifted(self, text: BundleText) -> LiftedEdge:
        """Return the lifted edge with the excerpt and the condition that ``text`` holds, both read from the bundle."""
        return LiftedEdge(
            far_document_id=self.far_document_id,
            edge_id=self.edge_id,
            created_at=self.created_at,
            excerpt=text.excerpt,
            condition=text.condition,
            is_optional=self.is_optional,
            basis=self.basis,
            procedure_title_i18n=self.procedure_title_i18n,
        )


@dataclass(frozen=True, slots=True)
class Neighbour:
    """A document one edge away, with the evidence of its oldest edge and whether every edge is optional."""

    document_id: UUID
    excerpt: str
    condition: str | None
    is_optional: bool
    basis: DiscoveryEdgeBasis
    procedure_title_i18n: dict[str, str]


def merge_neighbours(edges: Sequence[LiftedEdge]) -> list[Neighbour]:
    """Merge the edges of one side per far document; the oldest edge gives the evidence."""
    groups: dict[UUID, list[LiftedEdge]] = {}
    for edge in edges:
        groups.setdefault(edge.far_document_id, []).append(edge)
    return [_merged(group) for group in groups.values()]


def _merged(group: list[LiftedEdge]) -> Neighbour:
    """Return the neighbour of the edges of one far document, which all share that document."""
    oldest = min(group, key=lambda edge: (edge.created_at, edge.edge_id))
    return Neighbour(
        document_id=oldest.far_document_id,
        excerpt=oldest.excerpt,
        condition=oldest.condition,
        is_optional=all(edge.is_optional is True for edge in group),
        basis=oldest.basis,
        procedure_title_i18n=oldest.procedure_title_i18n,
    )
