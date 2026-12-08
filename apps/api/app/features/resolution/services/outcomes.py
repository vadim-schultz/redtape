"""Plan values: the outcome that a resolution plan proposes for one candidate."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from app.features.resolution.domain.names import NameKey
from app.models.resolution import AssignmentMethod


@dataclass(frozen=True, slots=True)
class PacketEntry:
    """One document offered to the adjudicator, with its raw score and its calibrated confidence."""

    document_id: uuid.UUID
    raw_score: float
    confidence: float


@dataclass(frozen=True, slots=True)
class AdjudicationPacket:
    """The closed set of documents that the adjudicator may pick from for one candidate."""

    candidate_id: uuid.UUID
    documents: tuple[PacketEntry, ...]


@dataclass(frozen=True, slots=True)
class Join:
    """Join ``target_id``. ``merge_ids`` are documents that the same candidate bridges, merged into the target."""

    target_id: uuid.UUID
    method: AssignmentMethod
    moved_from: uuid.UUID | None = None
    merge_ids: tuple[uuid.UUID, ...] = ()
    kind: Literal["join"] = "join"


@dataclass(frozen=True, slots=True)
class Create:
    """Create a singleton document for the candidate, because no document reaches the floor."""

    kind: Literal["create"] = "create"


@dataclass(frozen=True, slots=True)
class Adjudicate:
    """Hold the candidate for the closed-set adjudicator, with the packet of at most five documents."""

    packet: AdjudicationPacket
    kind: Literal["adjudicate"] = "adjudicate"


Outcome = Join | Create | Adjudicate


@dataclass(frozen=True, slots=True)
class ResolutionPlan:
    """What the resolver proposes for one candidate. Planning writes nothing; applying writes the outcome."""

    candidate_id: uuid.UUID
    name: NameKey
    source_title: str
    key: str
    raw_score: float
    confidence: float
    outcome: Outcome
