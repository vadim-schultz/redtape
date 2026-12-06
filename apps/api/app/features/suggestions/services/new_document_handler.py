"""Behaviour for ``new_document`` suggestions: validation, URL derivation, duplicate lookup and promotion."""

from __future__ import annotations

from typing import ClassVar, NamedTuple
from uuid import UUID

from app.features.suggestions.domain.slugs import pick_title, slugify
from app.features.suggestions.domain.suggestion_errors import PromotionConflictError, UnknownTaxonomyCodeError
from app.features.suggestions.domain.suggestion_results import Conflict
from app.features.suggestions.services.kind_dispatch import HandlerDeps
from app.features.taxonomy.service import TaxonomyCodeError
from app.models.suggestion import Suggestion
from app.schema.suggestion.payload import NewDocumentPayload
from app.url_normalization import normalize_url


class DocumentIdentity(NamedTuple):
    """What makes a `new_document` payload a duplicate: its promotion slug and, if it has one, its URL."""

    slug: str
    normalized_url: str | None


def _document_identity(payload: NewDocumentPayload) -> DocumentIdentity:
    url = None if payload.official_url is None else normalize_url(payload.official_url)
    return DocumentIdentity(slugify(pick_title(payload.title_i18n)), url)


class NewDocumentHandler:
    """Behaviour for `new_document` suggestions (chapters 3-4)."""

    payload_type: ClassVar[type[NewDocumentPayload]] = NewDocumentPayload

    def __init__(self, deps: HandlerDeps) -> None:
        """Bind the document port, taxonomy service and suggestion repository from the shared deps."""
        self._documents = deps.documents
        self._taxonomy = deps.taxonomy
        self._suggestions = deps.suggestions

    def validate(self, payload: NewDocumentPayload, *, jurisdiction_id: UUID) -> None:
        """Check that every canonical category code exists; the jurisdiction is not used here."""
        try:
            self._taxonomy.require_category_codes(payload.category_codes)
        except TaxonomyCodeError as exc:
            raise UnknownTaxonomyCodeError(str(exc)) from exc

    def normalized_url(self, payload: NewDocumentPayload) -> str | None:
        """Return the normalized official URL, if the payload has one."""
        return _document_identity(payload).normalized_url

    def conflicts(self, payload: NewDocumentPayload, *, jurisdiction_id: UUID) -> list[Conflict]:
        """Documents sharing the slug or URL, and pending suggestions sharing the URL."""
        identity = _document_identity(payload)
        document_ids = self._conflicting_documents(identity, jurisdiction_id)
        pending_ids = self._pending_with_url(jurisdiction_id, identity.normalized_url)
        return [Conflict("document", i) for i in document_ids] + [Conflict("suggestion", i) for i in pending_ids]

    def promote(self, suggestion: Suggestion) -> UUID:
        """Create the document unless its slug or URL was taken since the suggestion was filed."""
        payload = NewDocumentPayload.model_validate(suggestion.payload)
        identity = _document_identity(payload)
        self._check_still_free(identity, jurisdiction_id=suggestion.jurisdiction_id)
        document = self._documents.create_document(payload, suggestion.jurisdiction_id, identity.slug)
        return document.id

    def _check_still_free(self, identity: DocumentIdentity, *, jurisdiction_id: UUID) -> None:
        if self._conflicting_documents(identity, jurisdiction_id):
            raise PromotionConflictError(f"slug {identity.slug!r} was already taken in jurisdiction {jurisdiction_id}")

    def _conflicting_documents(self, identity: DocumentIdentity, jurisdiction_id: UUID) -> list[UUID]:
        return self._documents.find_conflicts(
            jurisdiction_id=jurisdiction_id, slug=identity.slug, normalized_url=identity.normalized_url
        )

    def _pending_with_url(self, jurisdiction_id: UUID, normalized_url: str | None) -> list[UUID]:
        if normalized_url is None:
            return []
        return self._suggestions.find_pending_by_url(jurisdiction_id=jurisdiction_id, normalized_url=normalized_url)
