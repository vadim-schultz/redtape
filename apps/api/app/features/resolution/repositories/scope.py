"""Document scope: the lowest common ancestor of the jurisdictions of a document's members."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.jurisdiction import Jurisdiction
from app.models.resolution import DocumentMember


def document_scope(session: Session, *, document_id: uuid.UUID) -> uuid.UUID | None:
    """Return the lowest jurisdiction that contains every member of ``document_id``, or None without members."""
    leaves = set(session.execute(_member_jurisdictions(document_id)).scalars().all())
    if not leaves:
        return None
    return lowest_common_ancestor(_parent_links(session, leaves), leaves)


def lowest_common_ancestor(
    parent_of: Mapping[uuid.UUID, uuid.UUID | None], leaves: Collection[uuid.UUID]
) -> uuid.UUID | None:
    """Return the deepest jurisdiction that contains every leaf, or None without leaves.

    ``parent_of`` maps each jurisdiction on the leaves' paths to its geographic parent.

    Every common ancestor lies on each leaf's path to the root, so the first node of one path that every path shares
    is the deepest one.
    """
    if not leaves:
        return None
    chains = [_chain(leaf, parent_of) for leaf in leaves]
    common = set.intersection(*(set(chain) for chain in chains))
    return next((node for node in chains[0] if node in common), None)


def _member_jurisdictions(document_id: uuid.UUID) -> Select:
    """Return the distinct jurisdictions of the candidates that are members of ``document_id``."""
    return (
        select(DiscoveryDocumentCandidate.jurisdiction_id)
        .join(DocumentMember, DocumentMember.candidate_id == DiscoveryDocumentCandidate.id)
        .where(DocumentMember.document_id == document_id)
        .distinct()
    )


def _parent_links(session: Session, leaves: Collection[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID | None]:
    """Return the geographic parent of each jurisdiction on the path from ``leaves`` up to the root."""
    walk = (
        select(Jurisdiction.id, Jurisdiction.geographic_parent_id)
        .where(Jurisdiction.id.in_(leaves))
        .cte("walk", recursive=True)
    )
    step = select(Jurisdiction.id, Jurisdiction.geographic_parent_id).join(
        walk, Jurisdiction.id == walk.c.geographic_parent_id
    )
    ancestry = walk.union(step)
    rows = session.execute(select(ancestry.c.id, ancestry.c.geographic_parent_id)).all()
    return {node_id: parent_id for node_id, parent_id in rows}


def _chain(leaf: uuid.UUID, parent_of: Mapping[uuid.UUID, uuid.UUID | None]) -> list[uuid.UUID]:
    """Return ``leaf`` followed by its ancestors, nearest first."""
    chain: list[uuid.UUID] = []
    node: uuid.UUID | None = leaf
    while node is not None and node not in chain:
        chain.append(node)
        node = parent_of.get(node)
    return chain
