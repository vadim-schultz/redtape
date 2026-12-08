"""Plan values: the outcome that a resolution plan proposes for one candidate."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from app.features.resolution.services.identity import CandidateIdentity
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
    """Join ``target_id``. ``moved_from`` is the document the candidate leaves, and ``merge_ids`` are the bridged documents."""

    target_id: uuid.UUID
    method: AssignmentMethod
    confidence: float
    moved_from: uuid.UUID | None = None
    merge_ids: tuple[uuid.UUID, ...] = ()
    kind: Literal["join"] = "join"


@dataclass(frozen=True, slots=True)
class Create:
    """Create a singleton document for the candidate, because no document reaches the floor."""

    kind: Literal["create"] = "create"


@dataclass(frozen=True, slots=True)
class Hold:
    """Keep the candidate in its current document, because no new document beats it by the hysteresis margin."""

    document_id: uuid.UUID
    confidence: float
    kind: Literal["hold"] = "hold"


@dataclass(frozen=True, slots=True)
class Adjudicate:
    """Hold the candidate for the closed-set adjudicator, with the packet of at most five documents."""

    packet: AdjudicationPacket
    kind: Literal["adjudicate"] = "adjudicate"


@dataclass(frozen=True, slots=True)
class Fragment:
    """A sentence fragment that names no document type. It has no document, no membership and no decision."""

    kind: Literal["fragment"] = "fragment"


Outcome = Join | Hold | Create | Adjudicate | Fragment


@dataclass(frozen=True, slots=True)
class ResolutionPlan:
    """What the resolver proposes for one candidate. Planning writes nothing; applying writes the outcome."""

    candidate_id: uuid.UUID
    identity: CandidateIdentity
    raw_score: float
    outcome: Outcome
