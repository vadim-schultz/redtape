"""Apply the reviewed private names: post the approved document items, and link nothing (D2, step 12)."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from discovery_ingest.items.models import RegistryItemIn, RegistryPutRequest, RegistryPutResponse
from discovery_ingest.linking.apply_read import read_proposals
from discovery_ingest.linking.apply_validate import approved_items

PUT_BATCH = 500
"""Items per ``PUT``; the request model accepts at most this many."""


class RegistryWriter(Protocol):
    """Put one registry request and return what the API answered."""

    def put(self, body: RegistryPutRequest) -> RegistryPutResponse:
        """Put ``body``; a repeat of the same body changes nothing."""
        ...


class ApplyReport(BaseModel):
    """The counts of one apply: the approved rows, what the registry created or already held, and what it refused."""

    approved: int
    created: int
    existing: int
    refused: list[str]


def apply_private(path: Path, writer: RegistryWriter) -> ApplyReport:
    """Validate the whole file at ``path``, post its approved rows, and return the counts; a bad file posts nothing."""
    items = approved_items(read_proposals(path))
    answers = [_put(writer, batch) for batch in _batches(items)]
    return ApplyReport(
        approved=len(items),
        created=sum(answer.created for answer in answers),
        existing=sum(answer.existing for answer in answers),
        refused=[name for answer in answers for name in answer.refused],
    )


def _batches(items: list[RegistryItemIn]) -> list[list[RegistryItemIn]]:
    """Split the items into requests of at most :data:`PUT_BATCH` items each."""
    return [items[start : start + PUT_BATCH] for start in range(0, len(items), PUT_BATCH)]


def _put(writer: RegistryWriter, batch: list[RegistryItemIn]) -> RegistryPutResponse:
    """Put one batch of document items, with no unnamed keys."""
    return writer.put(RegistryPutRequest(items=batch, unnamed_keys=[]))
