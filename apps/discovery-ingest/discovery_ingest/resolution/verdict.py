"""The verdict a worker posts: one of the closed set accept, new or abstain, validated before it leaves the worker."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Final, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from discovery_ingest.json_types import JsonObject
from discovery_ingest.resolution.reply import Reply

NONE_REPLY: Final = "none"
"""The reply that says no document of the packet is the candidate's document."""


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
    """The model cannot tell, so the candidate starts its own document and no merge is proposed."""

    model_config = ConfigDict(extra="forbid")

    verdict: Literal["abstain"]


VerdictUnion = AcceptVerdict | NewVerdict | AbstainVerdict
Verdict = Annotated[VerdictUnion, Field(discriminator="verdict")]
VERDICT_ADAPTER: Final[TypeAdapter[VerdictUnion]] = TypeAdapter(Verdict)
"""Validates a verdict payload against the closed set; a payload outside it never reaches the API."""


def verdict_payload(verdict: VerdictUnion) -> JsonObject:
    """Return the JSON object of ``verdict`` as the complete route takes it."""
    return verdict.model_dump(mode="json")


def verdict_for(reply: Reply | None, documents: Sequence[UUID]) -> VerdictUnion:
    """Return the verdict of ``reply`` for a packet that offers ``documents``.

    A reply that names one of the documents accepts it; ``none`` starts a new document; anything else, including no
    reply at all, abstains.
    """
    if reply is None:
        return abstain_verdict()
    if reply.document_id == NONE_REPLY:
        return _new()
    chosen = _uuid_or_none(reply.document_id)
    if chosen is not None and chosen in documents:
        return _accept(chosen)
    return abstain_verdict()


def abstain_verdict() -> VerdictUnion:
    """Return the abstain verdict, validated against the closed set."""
    return VERDICT_ADAPTER.validate_python({"verdict": "abstain"})


def _new() -> VerdictUnion:
    """Return the new verdict, validated against the closed set."""
    return VERDICT_ADAPTER.validate_python({"verdict": "new"})


def _accept(document_id: UUID) -> VerdictUnion:
    """Return the accept verdict for ``document_id``, validated against the closed set."""
    return VERDICT_ADAPTER.validate_python({"verdict": "accept", "document_id": str(document_id)})


def _uuid_or_none(text: str) -> UUID | None:
    try:
        return UUID(text)
    except ValueError:
        return None
