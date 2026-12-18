"""Which candidates a batch writes excerpts into, and the texts each one receives (S6)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.features.discovery.domain.candidate_key import candidate_key
from app.features.discovery.domain.errors import InvalidDiscoveryInputError
from app.features.discovery.domain.excerpt_bundle import BundleTarget, BundleText, edge_key, mention_key
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.lookups import require_catalogue
from app.models.discovery import DiscoveryDocumentCandidate
from app.schema.discovery.candidate_edges import CandidateEdgeItem
from app.schema.discovery.candidates import CandidateMentionItem


class TargetSet:
    """The candidates one batch writes into: one target each, in first-seen order."""

    def __init__(self, repository: DiscoveryRepository) -> None:
        """Bind the set to ``repository``, which finds the candidate row of each target that exists."""
        self._repo = repository
        self._slots: dict[tuple[UUID, str], BundleTarget] = {}

    def at(self, jurisdiction_id: UUID, key: str) -> BundleTarget:
        """Return the target of (``jurisdiction_id``, ``key``), created on first use with the id of its row, if any."""
        slot = (jurisdiction_id, key)
        if slot not in self._slots:
            existing = self._repo.get_candidate_by_key(jurisdiction_id=jurisdiction_id, key=key)
            known = None if existing is None else existing.id
            self._slots[slot] = BundleTarget(jurisdiction_id=jurisdiction_id, key=key, candidate_id=known)
        return self._slots[slot]

    def targets(self) -> list[BundleTarget]:
        """Return the targets in first-seen order."""
        return list(self._slots.values())


def mention_targets(repository: DiscoveryRepository, items: Sequence[CandidateMentionItem]) -> list[BundleTarget]:
    """Return one target per candidate that ``items`` mention, each with the excerpts of its mentions."""
    targets = TargetSet(repository)
    for item in items:
        jurisdiction_id = require_catalogue(repository, item.catalogue_service_id).jurisdiction_id
        target = targets.at(jurisdiction_id, candidate_key(item.title_i18n))
        target.texts[mention_key(item.catalogue_service_id, item.role, item.source_field)] = BundleText(
            item.excerpt, item.condition
        )
    return targets.targets()


def edge_targets(repository: DiscoveryRepository, items: Sequence[CandidateEdgeItem]) -> list[BundleTarget]:
    """Return one target per endpoint of each edge that the edge service writes, each with the edge's excerpt."""
    targets = TargetSet(repository)
    for item in items:
        ends = _endpoints(repository, item)
        if ends is None:
            continue
        parent, required = ends
        key = edge_key(parent.id, required.id, item.catalogue_service_id)
        text = BundleText(item.excerpt, item.condition)
        for end in ends:
            targets.at(end.jurisdiction_id, end.key).texts[key] = text
    return targets.targets()


def _endpoints(
    repository: DiscoveryRepository, item: CandidateEdgeItem
) -> tuple[DiscoveryDocumentCandidate, DiscoveryDocumentCandidate] | None:
    """Return the parent and required candidates of ``item``, or ``None`` when the edge service skips it."""
    if not item.excerpt.strip():
        return None
    jurisdiction_id = require_catalogue(repository, item.catalogue_service_id).jurisdiction_id
    parent = _find(repository, item.parent_title_i18n, jurisdiction_id)
    required = _find(repository, item.required_title_i18n, jurisdiction_id)
    if parent is None or required is None or parent.id == required.id:
        return None
    return parent, required


def _find(
    repository: DiscoveryRepository, title_i18n: dict[str, str], jurisdiction_id: UUID
) -> DiscoveryDocumentCandidate | None:
    """Return the candidate that ``title_i18n`` names in ``jurisdiction_id``, or ``None`` without a key or a row."""
    try:
        key = candidate_key(title_i18n)
    except InvalidDiscoveryInputError:
        return None
    return repository.get_candidate_by_key(jurisdiction_id=jurisdiction_id, key=key)
