"""Document groups as a pure rule: documents linked by close centroids form one group; no session, no database."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final
from uuid import UUID

GROUP_CODE_DIGITS: Final = 16
"""Hex digits of a group code; the digest covers the sorted member ids, so the same members name the same group."""


@dataclass(frozen=True, slots=True)
class CentroidPair:
    """Two live documents and the cosine similarity of their centroids."""

    left: UUID
    right: UUID
    similarity: float


@dataclass(frozen=True, slots=True)
class GroupPlan:
    """One group of two or more documents: its code, its members in id order and the weakest pair that links them."""

    code: str
    members: tuple[UUID, ...]
    confidence: float


def group_plans(pairs: Iterable[CentroidPair], threshold: float) -> tuple[GroupPlan, ...]:
    """Return one plan for each connected set of documents linked by pairs at or above ``threshold``.

    A linked set always holds two or more documents, because a pair names two distinct documents. The confidence is the
    similarity of the weakest pair in the set, so it never falls below ``threshold``.
    """
    linked = [pair for pair in pairs if pair.similarity >= threshold]
    neighbours = _neighbours(linked)
    return tuple(_plan(members, linked) for members in _components(neighbours))


def group_code(members: Sequence[UUID]) -> str:
    """Return the kebab-case code of a group with ``members``; the order of ``members`` does not change it."""
    joined = ",".join(str(member) for member in sorted(members))
    digest = hashlib.sha256(joined.encode("ascii")).hexdigest()[:GROUP_CODE_DIGITS]
    return f"group-{digest}"


def _neighbours(linked: Sequence[CentroidPair]) -> Mapping[UUID, frozenset[UUID]]:
    """Return the documents each document is linked to, in both directions."""
    adjacent: dict[UUID, set[UUID]] = defaultdict(set)
    for pair in linked:
        adjacent[pair.left].add(pair.right)
        adjacent[pair.right].add(pair.left)
    return {document: frozenset(others) for document, others in adjacent.items()}


def _components(neighbours: Mapping[UUID, frozenset[UUID]]) -> list[tuple[UUID, ...]]:
    """Return the connected sets of documents, each in id order, in id order of their first member."""
    seen: set[UUID] = set()
    components: list[tuple[UUID, ...]] = []
    for start in sorted(neighbours):
        if start in seen:
            continue
        members = _reach(start, neighbours)
        seen.update(members)
        components.append(tuple(sorted(members)))
    return components


def _reach(start: UUID, neighbours: Mapping[UUID, frozenset[UUID]]) -> set[UUID]:
    """Return every document reachable from ``start`` through the links."""
    reached = {start}
    frontier = [start]
    while frontier:
        for other in neighbours[frontier.pop()]:
            if other not in reached:
                reached.add(other)
                frontier.append(other)
    return reached


def _plan(members: tuple[UUID, ...], linked: Sequence[CentroidPair]) -> GroupPlan:
    """Return the plan of ``members``, whose confidence is the weakest pair that links them."""
    inside = set(members)
    weakest = min(pair.similarity for pair in linked if pair.left in inside)
    return GroupPlan(code=group_code(members), members=members, confidence=min(1.0, max(0.0, weakest)))
