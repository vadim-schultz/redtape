"""Behaviour for ``new_requirement`` suggestions: edge validation, duplicate lookup and promotion."""

from __future__ import annotations

from typing import ClassVar
from uuid import UUID

from app.features.suggestions.domain.suggestion_errors import CycleError, PromotionConflictError, UnknownDocumentError
from app.features.suggestions.domain.suggestion_results import Conflict
from app.features.suggestions.services.kind_dispatch import HandlerDeps
from app.models.suggestion import Suggestion
from app.schema.suggestion.payload import NewRequirementPayload


class NewRequirementHandler:
    """Behaviour for `new_requirement` suggestions (chapter 8)."""

    payload_type: ClassVar[type[NewRequirementPayload]] = NewRequirementPayload

    def __init__(self, deps: HandlerDeps) -> None:
        """Bind the document port and suggestion repository; requirement edges need no taxonomy."""
        self._documents = deps.documents
        self._suggestions = deps.suggestions

    def validate(self, payload: NewRequirementPayload, *, jurisdiction_id: UUID) -> None:
        """Check both documents are in the jurisdiction and the edge does not close a cycle."""
        self._check_in_scope(payload.parent_document_id, jurisdiction_id)
        self._check_in_scope(payload.required_document_id, jurisdiction_id)
        if self._documents.requires_directly(payload.required_document_id, payload.parent_document_id):
            raise CycleError("the required document already requires the parent document")

    def _check_in_scope(self, document_id: UUID, jurisdiction_id: UUID) -> None:
        if not self._in_scope(document_id, jurisdiction_id):
            raise UnknownDocumentError(f"document {document_id} is not in this jurisdiction")

    def _in_scope(self, document_id: UUID, jurisdiction_id: UUID) -> bool:
        return self._documents.jurisdiction_of_document(document_id) == jurisdiction_id

    def normalized_url(self, payload: NewRequirementPayload) -> str | None:
        """Return None: requirement edges have no URL to deduplicate on."""
        return None

    def conflicts(self, payload: NewRequirementPayload, *, jurisdiction_id: UUID) -> list[Conflict]:
        """List the existing requirement for this edge and the pending suggestions proposing it."""
        conflicts: list[Conflict] = []
        existing = self._documents.existing_requirement(
            jurisdiction_id=jurisdiction_id,
            parent_document_id=payload.parent_document_id,
            required_document_id=payload.required_document_id,
        )
        if existing is not None:
            conflicts.append(Conflict("document_requirement", existing))
        pending_ids = self._suggestions.find_pending_edge(
            jurisdiction_id=jurisdiction_id,
            parent_document_id=payload.parent_document_id,
            required_document_id=payload.required_document_id,
        )
        return conflicts + [Conflict("suggestion", i) for i in pending_ids]

    def promote(self, suggestion: Suggestion) -> UUID:
        """Create the requirement unless the edge became invalid since the suggestion was filed."""
        payload = NewRequirementPayload.model_validate(suggestion.payload)
        self._check_still_valid(payload, jurisdiction_id=suggestion.jurisdiction_id)
        requirement = self._documents.create_requirement(
            payload.parent_document_id, payload.required_document_id, suggestion.jurisdiction_id, payload.notes_i18n
        )
        return requirement.id

    def _check_still_valid(self, payload: NewRequirementPayload, *, jurisdiction_id: UUID) -> None:
        self._check_still_in_scope(payload.parent_document_id, jurisdiction_id)
        self._check_still_in_scope(payload.required_document_id, jurisdiction_id)
        self._check_no_new_cycle(payload)
        self._check_no_duplicate_edge(payload, jurisdiction_id=jurisdiction_id)

    def _check_still_in_scope(self, document_id: UUID, jurisdiction_id: UUID) -> None:
        if not self._in_scope(document_id, jurisdiction_id):
            raise PromotionConflictError(f"document {document_id} is no longer in jurisdiction {jurisdiction_id}")

    def _check_no_new_cycle(self, payload: NewRequirementPayload) -> None:
        if self._documents.requires_directly(payload.required_document_id, payload.parent_document_id):
            raise PromotionConflictError("promoting this edge would create a direct cycle")

    def _check_no_duplicate_edge(self, payload: NewRequirementPayload, *, jurisdiction_id: UUID) -> None:
        existing = self._documents.existing_requirement(
            jurisdiction_id=jurisdiction_id,
            parent_document_id=payload.parent_document_id,
            required_document_id=payload.required_document_id,
        )
        if existing is not None:
            raise PromotionConflictError(f"requirement edge {existing} already exists")
