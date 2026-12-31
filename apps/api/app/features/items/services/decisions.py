"""Use case of ``PUT /entries/{text_sha256}/decision``: check the I4 approval and the shape, then store the decision (D2)."""

from __future__ import annotations

from app.features.discovery.domain.errors import DiscoveryNotFoundError, InvalidDiscoveryInputError
from app.features.items.domain.decisions import (
    DecisionDraft,
    LinkDraft,
    check_links,
    require_approved,
    unknown_documents,
)
from app.features.items.repositories.decisions import DecisionRepository
from app.features.items.services.entry_list import summary_of
from app.schema.items.machine import EntryDecisionPutRequest, EntryDecisionSummary


class DecisionService:
    """Store one decision of an entry text, and refuse what I4 and the link rules forbid.

    A version that is not approved, a text that no entry holds, and a link that is not a registry document item are
    refused, and nothing is written for them.
    """

    def __init__(self, repository: DecisionRepository, *, approved_linker_version: str | None) -> None:
        """Bind the service to ``repository`` and to the linker version the API approves."""
        self._repo = repository
        self._approved = approved_linker_version

    def put_decision(self, text_sha256: str, body: EntryDecisionPutRequest) -> EntryDecisionSummary:
        """Store ``body`` for the text and return the decision as stored; a repeat of the body changes nothing."""
        require_approved(body.linker_version, self._approved)
        if not self._repo.text_exists(text_sha256):
            raise DiscoveryNotFoundError("no catalogue entry holds this text")
        draft = _draft(text_sha256, body)
        check_links(draft)
        self._check_registry_documents(draft)
        self._repo.write_decision(draft)
        return summary_of(self._repo.stored(text_sha256))

    def _check_registry_documents(self, draft: DecisionDraft) -> None:
        registry = self._repo.registry_document_ids(draft.document_ids)
        if unknown_documents(draft.document_ids, registry):
            raise InvalidDiscoveryInputError("a link names no registry document item")


def _draft(text_sha256: str, body: EntryDecisionPutRequest) -> DecisionDraft:
    """Return the draft of one request body for the text with ``text_sha256``."""
    links = tuple(
        LinkDraft(document_id=link.document_id, finder_model=link.finder_model, confirmer_model=link.confirmer_model)
        for link in body.links
    )
    return DecisionDraft(
        text_sha256=text_sha256,
        linker_version=body.linker_version,
        candidates_sha256=body.candidates_sha256,
        outcome=body.outcome,
        attempts=body.attempts,
        links=links,
    )
