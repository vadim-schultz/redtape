"""Wire models of the item registry routes, and the counts one naming run reports (D1, step 8)."""

from __future__ import annotations

from typing import Annotated, Literal, get_args
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from discovery_ingest.items.rules import ItemKind

LeikaKey = Annotated[str, StringConstraints(pattern=r"^[0-9]{14}$")]
"""A service key: exactly 14 digits."""
MAX_NAME_LENGTH = 200


class RegistryKeyRead(BaseModel):
    """One undecided service key with its German service title."""

    key: LeikaKey
    title: str


class RegistryKeysResponse(BaseModel):
    """One page of undecided keys; ``next_cursor`` is ``None`` after the last page."""

    items: list[RegistryKeyRead]
    next_cursor: LeikaKey | None = None


class RegistryItemIn(BaseModel):
    """One item of a ``PUT``: its name, its kind and the service keys that name it."""

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    item_kind: ItemKind
    keys: list[LeikaKey] = Field(default_factory=list)


class RegistryPutRequest(BaseModel):
    """A ``PUT`` of items, and the keys that no item names."""

    items: list[RegistryItemIn] = Field(default_factory=list, max_length=500)
    unnamed_keys: list[LeikaKey] = Field(default_factory=list, max_length=1000)


class RegistryPutResponse(BaseModel):
    """What one ``PUT`` created, found and assigned, and what it refused or left in conflict."""

    created: int
    existing: int
    keys_assigned: int
    keys_unnamed: int
    refused: list[str]
    conflicts: list[LeikaKey]


class RegistryItemRead(BaseModel):
    """One registry item: its id, its name and its kind."""

    id: UUID
    name: str
    item_kind: ItemKind


class RegistryListResponse(BaseModel):
    """Every registry item."""

    items: list[RegistryItemRead]


Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
"""A SHA-256 digest in lower-case hex: an entry text, or the sorted candidate ids of a decision."""
DecisionOutcome = Literal["decided", "invalid"]
"""What the linker reached for one entry text: links, or no usable answer."""


class EntryDecisionRead(BaseModel):
    """The decision of one entry text as the API stores it, without its links."""

    linker_version: str
    candidates_sha256: Sha256Hex
    outcome: DecisionOutcome
    attempts: int
    link_count: int


class EntryRead(BaseModel):
    """One distinct entry text with the number of services that hold it and its decision, if any."""

    text_sha256: Sha256Hex
    text: str
    service_count: int
    decision: EntryDecisionRead | None = None


class EntriesPage(BaseModel):
    """One page of distinct entry texts; ``next_cursor`` is ``None`` after the last page."""

    entries: list[EntryRead]
    approved_linker_version: str | None = None
    next_cursor: Sha256Hex | None = None


class EntryLinkOut(BaseModel):
    """One link of a decision: the item and the two models that found and confirmed it."""

    document_id: UUID
    finder_model: str = Field(min_length=1, max_length=100)
    confirmer_model: str = Field(min_length=1, max_length=100)


class EntryDecisionPut(BaseModel):
    """One decision of an entry text, sent to the API; a link is kept only with a decided reply."""

    linker_version: str = Field(min_length=1, max_length=64)
    candidates_sha256: Sha256Hex
    outcome: DecisionOutcome
    attempts: int = Field(ge=1, le=3)
    links: list[EntryLinkOut] = Field(default_factory=list, max_length=100)


DescribeOutcome = Literal["stored", "unchanged", "stale", "rejected", "failed"]
"""What the run did with one due item: the API stored, kept or refused its text, the guard rejected the reply, or a call failed."""


def _zero_counts() -> dict[DescribeOutcome, int]:
    """Return a count of zero for every outcome of a described item."""
    return dict.fromkeys(get_args(DescribeOutcome), 0)


class DescribeReport(BaseModel):
    """The counts that one ``items describe`` run prints as its JSON report: one count for each outcome of an item."""

    counts: dict[DescribeOutcome, int] = Field(default_factory=_zero_counts)

    def bump(self, outcome: DescribeOutcome) -> None:
        """Count one item that ended with ``outcome``."""
        self.counts[outcome] += 1

    @property
    def items_seen(self) -> int:
        """Return how many due items the run ended with an outcome."""
        return sum(self.counts.values())

    @property
    def stored(self) -> int:
        """Return how many descriptions the API stored."""
        return self.counts["stored"]

    @property
    def rejected(self) -> int:
        """Return how many replies the guard rejected."""
        return self.counts["rejected"]

    @property
    def failed(self) -> int:
        """Return how many items failed on a model or a post error."""
        return self.counts["failed"]


class NamingReport(BaseModel):
    """The counts that one ``items name`` run prints as its JSON report."""

    keys_seen: int = 0
    keys_without_kind: int = 0
    keys_unnamed: int = 0
    names_refused: int = 0
    conflicts: int = 0
    items_sent: int = 0
    batches_failed: int = 0


__all__ = [
    "DescribeReport",
    "DescriptionDueRead",
    "DescriptionPut",
    "DescriptionPutResponse",
    "DescriptionsDuePage",
    "EntriesPage",
    "EntryDecisionPut",
    "EntryDecisionRead",
    "EntryLinkOut",
    "EntryRead",
    "LeikaKey",
    "NamingReport",
    "RegistryItemIn",
    "RegistryKeyRead",
    "RegistryKeysResponse",
    "RegistryPutRequest",
    "RegistryPutResponse",
]


class DescriptionDueRead(BaseModel):
    """One registry item whose description is due, with the excerpts it is described from (D3a, step 2)."""

    document_id: UUID
    name: str
    input_hash: str
    excerpts: list[str] = Field(min_length=1, max_length=8)


class DescriptionsDuePage(BaseModel):
    """One page of due descriptions; ``next_cursor`` is ``None`` on the last page."""

    items: list[DescriptionDueRead] = Field(default_factory=list)
    next_cursor: str | None = None


class DescriptionPut(BaseModel):
    """One stored description, with the input hash it was built from and the model that wrote it."""

    description: str = Field(min_length=1, max_length=280)
    input_hash: str
    model: str = Field(min_length=1, max_length=200)


class DescriptionPutResponse(BaseModel):
    """The API's answer to a description: stored, unchanged, or stale."""

    status: Literal["stored", "unchanged", "stale"]


class RefreshPageResponse(BaseModel):
    """The counts of one refresh page, and the cursor of the next page (``None`` on the last page)."""

    categories: int = Field(ge=0)
    translation_tasks: int = Field(ge=0)
    search_texts: int = Field(ge=0)
    next_cursor: UUID | None = None


class DueEmbeddingRead(BaseModel):
    """One item text that needs a vector: the item, its locale, the text and the hash it was built from (D4b)."""

    document_id: UUID
    locale: str
    text: str
    text_hash: str


class DueEmbeddingsPage(BaseModel):
    """One page of due item texts; ``next_cursor`` is ``None`` on the last page.

    ``skipped_corrupt`` counts the corrupt texts that the page skipped.
    """

    items: list[DueEmbeddingRead] = Field(default_factory=list)
    next_cursor: str | None = None
    skipped_corrupt: int = 0


MAX_EMBEDDING_PUT = 100
"""The vectors one embeddings put carries at most; the API refuses more."""


class EmbeddingVectorPut(BaseModel):
    """One vector of an embeddings put, with the text hash it was computed from."""

    document_id: UUID
    locale: str = Field(min_length=1, max_length=16)
    text_hash: str = Field(min_length=1, max_length=64)
    embedding: list[float] = Field(min_length=1)


class EmbeddingsPut(BaseModel):
    """The model that computed the vectors, and one batch of them."""

    model: str = Field(min_length=1, max_length=100)
    vectors: list[EmbeddingVectorPut] = Field(min_length=1, max_length=MAX_EMBEDDING_PUT)


class EmbeddingOutcomeRead(BaseModel):
    """What the API did with one vector: stored, stale, or rejected with a reason."""

    document_id: UUID
    locale: str
    outcome: Literal["stored", "stale", "rejected"]
    reason: str | None = None


class EmbeddingsPutResponse(BaseModel):
    """One outcome per vector of the put, in request order."""

    items: list[EmbeddingOutcomeRead] = Field(default_factory=list)
