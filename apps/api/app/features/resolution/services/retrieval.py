"""Retrieval: the documents a candidate may join, from its exact alias hits and its nearest assigned members."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.features.resolution.domain.names import NameKey
from app.features.resolution.repositories.aliases import aliases_matching
from app.features.resolution.repositories.neighbours import Neighbour, NeighbourQuery, nearest_assigned_members
from app.features.resolution.repositories.ports import VectorScanSetup
from app.features.resolution.services.policy import ResolutionPolicy
from app.models.search import CANONICAL_LOCALE


@dataclass(frozen=True, slots=True)
class Retrieved:
    """The documents with an exact alias for the candidate's name, and the candidate's nearest assigned members."""

    exact_ids: frozenset[uuid.UUID]
    neighbours: tuple[Neighbour, ...]


class Retriever:
    """Find the candidates of one resolver run, with the policy and the vector scan injected."""

    def __init__(self, *, policy: ResolutionPolicy, scan: VectorScanSetup) -> None:
        """Hold the neighbour limit, the embedding model and the vector scan setup."""
        self.policy = policy
        self.scan = scan

    def retrieve(self, session: Session, candidate_id: uuid.UUID, name: NameKey) -> Retrieved:
        """Return the exact alias documents and the nearest assigned members of ``candidate_id`` for ``name``."""
        matches = aliases_matching(session, locale=CANONICAL_LOCALE, normalized_text=name.value)
        query = NeighbourQuery(
            candidate_id=candidate_id,
            model=self.policy.embedding_model,
            limit=self.policy.neighbour_limit,
        )
        neighbours = nearest_assigned_members(session, query, scan=self.scan)
        return Retrieved(
            exact_ids=frozenset(match.document_id for match in matches),
            neighbours=tuple(neighbours),
        )
