"""Wire models of the resolution machine routes: claimed packets, the verdicts posted back and the queue summary."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

MAX_BODY_BYTES: Final = 2 * 1024 * 1024
"""The largest request body a resolution route accepts."""
MAX_ITEMS: Final = 50
"""The most packets a claim leases and the most verdicts a completion settles in one request."""


class ResolutionClaimRequest(BaseModel):
    """How many candidates the caller asks to lease."""

    limit: int = Field(ge=1, le=MAX_ITEMS)


class PacketDocument(BaseModel):
    """One document the adjudicator may choose, with its raw score and its calibrated confidence."""

    document_id: UUID
    title_i18n: dict[str, str]
    raw_score: float
    confidence: float


class ClaimedResolutionTask(BaseModel):
    """A leased candidate in the ambiguous band, with the closed set of documents it may join."""

    task_id: UUID
    candidate_id: UUID
    title: str
    lease_expires_at: datetime
    documents: list[PacketDocument]


class ResolutionClaimResponse(BaseModel):
    """The packets that a claim leased; candidates the resolver settled on its own are not listed."""

    items: list[ClaimedResolutionTask]


class AcceptVerdict(BaseModel):
    """The candidate belongs to one document of its packet."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["accept"]
    document_id: UUID


class NewVerdict(BaseModel):
    """None of the packet's documents is the candidate's document, so the candidate starts its own."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["new"]


class AbstainVerdict(BaseModel):
    """The adjudicator cannot tell, so the candidate starts its own document and no merge is proposed."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["abstain"]


ResolutionVerdict = Annotated[AcceptVerdict | NewVerdict | AbstainVerdict, Field(discriminator="verdict")]
"""The closed set of verdicts. A verdict outside this union changes no state."""
VERDICT_ADAPTER: Final[TypeAdapter[AcceptVerdict | NewVerdict | AbstainVerdict]] = TypeAdapter(ResolutionVerdict)
"""Validates a posted verdict against :data:`ResolutionVerdict` before the queue reads it."""


class ResolutionCompleteItem(BaseModel):
    """One verdict for one leased task; the verdict stays raw until the queue validates it."""

    task_id: UUID
    verdict: JsonValue


class ResolutionCompleteRequest(BaseModel):
    """The verdicts a worker posts back."""

    items: list[ResolutionCompleteItem] = Field(min_length=1, max_length=MAX_ITEMS)


class ResolutionVerdictOutcome(StrEnum):
    """Whether a posted verdict changed state."""

    APPLIED = "applied"
    REJECTED = "rejected"


class ResolutionItemResult(BaseModel):
    """The result of one posted verdict, with the reason when it was rejected."""

    task_id: UUID
    outcome: ResolutionVerdictOutcome
    reason: str | None = None


class ResolutionCompleteResponse(BaseModel):
    """One result for each posted verdict, in request order."""

    items: list[ResolutionItemResult]


class ResolutionSummaryResponse(BaseModel):
    """The resolution queue by status, and how many pending tasks are ready to lease now."""

    pending: int
    claimed: int
    completed: int
    failed: int
    ready: int
