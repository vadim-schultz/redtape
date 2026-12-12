"""Wire models of the resolution machine routes; they mirror ``app/schema/resolution/machine.py`` of the API."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from discovery_ingest.json_types import JsonObject

MAX_ITEMS: Final = 50
"""The most packets a claim leases and the most verdicts a completion settles in one request."""
MAX_SUMMARY_EXCERPTS: Final = 8
"""The most excerpts one summary task carries; the summary prompt is closed over them (DD20)."""
MAX_EXCERPT_CHARS: Final = 300
"""The longest excerpt a summary task carries, in characters (DD20)."""
SUMMARY_TEXT_MAX_CHARS: Final = 280
"""The longest summary text the API accepts; the summary guard enforces the same limit."""
MAX_BLOCK_REASON_CHARS: Final = 200
"""The longest reason a worker may give for a blocked summary."""


class PacketDocument(BaseModel):
    """One document a packet offers, with its raw score and its calibrated confidence."""

    document_id: UUID
    title_i18n: dict[str, str]
    raw_score: float
    confidence: float


class ClaimedPacket(BaseModel):
    """A leased candidate in the ambiguous band, with the closed set of documents it may join."""

    task_id: UUID
    candidate_id: UUID
    title: str
    lease_expires_at: datetime
    documents: list[PacketDocument]


class ClaimResponse(BaseModel):
    """The packets one claim leased."""

    items: list[ClaimedPacket]


class CompleteItem(BaseModel):
    """One verdict for one leased task; the verdict is the closed-set payload the API validates."""

    task_id: UUID
    verdict: JsonObject


class CompleteRequest(BaseModel):
    """The verdicts a worker posts in one request."""

    items: list[CompleteItem] = Field(min_length=1, max_length=MAX_ITEMS)


class ItemResult(BaseModel):
    """The outcome of one posted verdict; a rejected verdict changed nothing."""

    task_id: UUID
    outcome: Literal["applied", "rejected"]
    reason: str | None = None


class CompleteResponse(BaseModel):
    """One result for each posted verdict, in request order."""

    items: list[ItemResult]


class ResolutionSummary(BaseModel):
    """The resolution queue by status, and how many pending packets are ready to lease now."""

    pending: int
    claimed: int
    completed: int
    failed: int
    ready: int


class ClaimedSummaryTask(BaseModel):
    """A leased summary task: the capped excerpts of one document, and the hash that names them."""

    task_id: UUID
    document_id: UUID
    input_hash: str = Field(min_length=64, max_length=64)
    lease_expires_at: datetime
    excerpts: list[Annotated[str, Field(max_length=MAX_EXCERPT_CHARS)]] = Field(
        min_length=1, max_length=MAX_SUMMARY_EXCERPTS
    )


class SummaryClaimResponse(BaseModel):
    """The summary tasks one claim leased; a document whose summary is current is settled and not listed."""

    items: list[ClaimedSummaryTask]


class SummaryText(BaseModel):
    """A summary the worker wrote from the packet; it must fit the card."""

    model_config = ConfigDict(extra="forbid")

    outcome: Literal["summary"]
    text: str = Field(min_length=1, max_length=SUMMARY_TEXT_MAX_CHARS)


class SummaryBlocked(BaseModel):
    """The worker has no summary that passes its guard; the task fails and no summary is written."""

    model_config = ConfigDict(extra="forbid")

    outcome: Literal["blocked"]
    reason: str = Field(min_length=1, max_length=MAX_BLOCK_REASON_CHARS)


SummaryResult = Annotated[SummaryText | SummaryBlocked, Field(discriminator="outcome")]
"""The closed set of summary results; the API rejects a result outside it."""


class SummaryCompleteItem(BaseModel):
    """One summary result for one leased summary task."""

    task_id: UUID
    result: SummaryResult


class SummaryCompleteRequest(BaseModel):
    """The summary results a worker posts in one request."""

    items: list[SummaryCompleteItem] = Field(min_length=1, max_length=MAX_ITEMS)
