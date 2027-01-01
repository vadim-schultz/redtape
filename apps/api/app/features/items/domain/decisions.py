"""Rules of one link decision: the approved version (I4), an invalid reply that holds no link, one link per document."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.discovery.domain.errors import InvalidDiscoveryInputError
from app.features.items.domain.errors import LinkerNotApprovedError


@dataclass(frozen=True, slots=True)
class LinkDraft:
    """One link of a decision: the document and the two models that chose it."""

    document_id: UUID
    finder_model: str
    confirmer_model: str


@dataclass(frozen=True, slots=True)
class DecisionDraft:
    """One decision as the service stores it: an outcome, its attempts and the links of a decided reply."""

    text_sha256: str
    linker_version: str
    candidates_sha256: str
    outcome: str
    attempts: int
    links: tuple[LinkDraft, ...]

    @property
    def document_ids(self) -> tuple[UUID, ...]:
        """Return the document of each link, in request order."""
        return tuple(link.document_id for link in self.links)


def require_approved(linker_version: str, approved: str | None) -> None:
    """Raise :class:`LinkerNotApprovedError` unless ``linker_version`` is the approved version; unset approves none."""
    if approved is None or linker_version != approved:
        raise LinkerNotApprovedError()


def check_links(draft: DecisionDraft) -> None:
    """Raise :class:`InvalidDiscoveryInputError` when an invalid reply carries links or a document is linked twice."""
    if draft.outcome == "invalid" and draft.links:
        raise InvalidDiscoveryInputError("an invalid decision holds no links")
    if len(set(draft.document_ids)) != len(draft.document_ids):
        raise InvalidDiscoveryInputError("a decision links each document once")


def unknown_documents(requested: Sequence[UUID], registry: set[UUID]) -> list[UUID]:
    """Return the requested documents that are not registry document items, in request order."""
    return [document_id for document_id in requested if document_id not in registry]
