"""Description schemas of the item registry: the due items with their excerpts, and the stored German text (D3a)."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
"""A lowercase hexadecimal SHA-256 digest, as the input hash and the digests of the description rule carry it."""
MAX_EXCERPTS = 8
"""The most excerpts that one due item carries to the model."""
MAX_EXCERPT_CHARS = 300
"""The most characters of one excerpt."""
DescriptionStatus = Literal["stored", "unchanged", "stale"]
"""The outcome of one stored description: written, the same as before, or built from inputs that have changed."""


class DescriptionDueRead(BaseModel):
    """One registry item whose description is due: its name, its input hash and the excerpts to describe it from."""

    document_id: UUID
    name: str
    input_hash: Sha256Hex
    excerpts: list[str] = Field(min_length=1, max_length=MAX_EXCERPTS)


class DescriptionsDueResponse(BaseModel):
    """One page of due items; ``next_cursor`` is the last item id of a full page, else ``None``."""

    items: list[DescriptionDueRead]
    next_cursor: str | None


class DescriptionPutRequest(BaseModel):
    """One stored German description, with the input hash it was built from and the model that wrote it."""

    description: str = Field(min_length=1, max_length=280)
    input_hash: Sha256Hex
    model: str = Field(min_length=1, max_length=200)


class DescriptionPutResponse(BaseModel):
    """The outcome of one stored description: written, the same as the stored one, or built from older inputs."""

    status: DescriptionStatus
