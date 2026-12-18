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

Slots = dict[tuple[UUID, str], BundleTarget]


def mention_targets(repository: DiscoveryRepository, items: Sequence[CandidateMentionItem]) -> list[BundleTarget]:
    """Return one target per candidate that ``items`` mention, each with the excerpts of its mentions."""
    slots: Slots = {}
    for item in items:
        jurisdiction_id = require_catalogue(repository, item.catalogue_service_id).jurisdiction_id
        target = _slot(repository, slots, jurisdiction_id, candidate_key(item.title_i18n))
        target.texts[mention_key(item.catalogue_service_id, item.role, item.source_field)] = BundleText(
            item.excerpt, item.condition
        )
    return list(slots.values())


def edge_targets(repository: DiscoveryRepository, items: Sequence[CandidateEdgeItem]) -> list[BundleTarget]:
    """Return one target per endpoint of each edge that the edge service writes, each with the edge's excerpt."""
    slots: Slots = {}
    for item in items:
        ends = _endpoints(repository, item)
        if ends is None:
            continue
        parent, required = ends
        key = edge_key(parent.id, required.id, item.catalogue_service_id)
        text = BundleText(item.excerpt, item.condition)
        for end in ends:
            _slot_of(repository, slots, end).texts[key] = text
    return list(slots.values())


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


def _slot_of(repository: DiscoveryRepository, slots: Slots, candidate: DiscoveryDocumentCandidate) -> BundleTarget:
    """Return the target of an existing ``candidate``, created on first use."""
    return _slot(repository, slots, candidate.jurisdiction_id, candidate.key, candidate_id=candidate.id)


def _slot(
    repository: DiscoveryRepository,
    slots: Slots,
    jurisdiction_id: UUID,
    key: str,
    *,
    candidate_id: UUID | None = None,
) -> BundleTarget:
    """Return the target of (``jurisdiction_id``, ``key``), created on first use with the row's id when one exists."""
    slot = (jurisdiction_id, key)
    if slot not in slots:
        known = candidate_id if candidate_id is not None else _existing_id(repository, jurisdiction_id, key)
        slots[slot] = BundleTarget(jurisdiction_id=jurisdiction_id, key=key, candidate_id=known)
    return slots[slot]


def _existing_id(repository: DiscoveryRepository, jurisdiction_id: UUID, key: str) -> UUID | None:
    """Return the id of the candidate row of (``jurisdiction_id``, ``key``), or ``None`` for a new candidate."""
    existing = repository.get_candidate_by_key(jurisdiction_id=jurisdiction_id, key=key)
    return None if existing is None else existing.id
