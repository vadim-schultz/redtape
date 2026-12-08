"""Wire models of the resolution machine routes; they mirror ``app/schema/resolution/machine.py`` of the API."""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from discovery_ingest.json_types import JsonObject

MAX_ITEMS: Final = 50
"""The most packets a claim leases and the most verdicts a completion settles in one request."""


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
