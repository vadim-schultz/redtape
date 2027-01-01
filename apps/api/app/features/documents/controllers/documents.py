"""HTTP endpoints for the read-only document catalog."""

from __future__ import annotations

from typing import Annotated, TypeVar
from uuid import UUID

from litestar import Controller, get
from litestar.exceptions import HTTPException, NotFoundException
from litestar.params import Parameter
from litestar.response import Redirect
from litestar.status_codes import HTTP_307_TEMPORARY_REDIRECT

from app.features.documents.controllers.query import DocumentListQuery
from app.features.documents.services.document_lists import DocumentListService
from app.features.documents.services.document_related import DocumentRelatedService
from app.features.documents.services.documents import DocumentMoved, DocumentService
from app.features.taxonomy.service import TaxonomyCodeError
from app.schema.document.members import DocumentMemberListResponse
from app.schema.document.read import DocumentCardListResponse, DocumentDetail
from app.schema.document.related import DocumentRelatedResponse
from app.schema.items.page import UsedForPage
from app.shared.locale import ResolvedLocale

DOCUMENTS_PATH = "/api/v1/documents"
"""The public path of the document catalog; the router mounts the controller here."""


_Found = TypeVar("_Found")


def _answer(outcome: _Found | DocumentMoved | None, *, suffix: str = "") -> _Found | Redirect:
    """Return the outcome of a lookup: 404 when absent, a 307 to the survivor of a tombstone, else the value."""
    if outcome is None:
        raise NotFoundException("Document not found")
    if isinstance(outcome, DocumentMoved):
        return Redirect(path=f"{DOCUMENTS_PATH}/{outcome.survivor_id}{suffix}", status_code=HTTP_307_TEMPORARY_REDIRECT)
    return outcome


class DocumentsController(Controller):
    """Read-only document catalog (Wave 1)."""

    path = "/"

    @get("/", sync_to_thread=True)
    def list_documents(
        self, document_list_service: DocumentListService, locale: ResolvedLocale, document_query: DocumentListQuery
    ) -> DocumentCardListResponse:
        """Return one page of document cards; an unknown taxonomy code is a 422, not an empty page."""
        try:
            return document_list_service.list_documents(
                locale=locale.code,
                enabled_locales=locale.enabled,
                filters=document_query.filters,
                options=document_query.options,
                offset=document_query.page.offset,
                limit=document_query.page.limit,
            )
        except TaxonomyCodeError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @get("/{document_id:uuid}", sync_to_thread=True)
    def get_document(
        self, document_service: DocumentService, locale: ResolvedLocale, document_id: UUID
    ) -> DocumentDetail | Redirect:
        """Return one localized document; a tombstone redirects in one hop to its live survivor, else 404."""
        return _answer(
            document_service.get_document_detail(
                document_id=document_id, locale=locale.code, enabled_locales=locale.enabled
            )
        )

    @get("/{document_id:uuid}/used-for", sync_to_thread=True)
    def list_used_for(
        self,
        document_service: DocumentService,
        locale: ResolvedLocale,
        document_id: UUID,
        offset: Annotated[int, Parameter(ge=0)] = 0,
        limit: Annotated[int, Parameter(ge=1, le=100)] = 50,
    ) -> UsedForPage:
        """Return one window of the used-for lines of a registry item in the request locale; any other document is a 404."""
        page = document_service.used_for(document_id=document_id, offset=offset, limit=limit, locale=locale.code)
        if page is None:
            raise NotFoundException("Document not found")
        return page

    @get("/{document_id:uuid}/members", sync_to_thread=True)
    def list_members(
        self, document_service: DocumentService, locale: ResolvedLocale, document_id: UUID
    ) -> DocumentMemberListResponse | Redirect:
        """Return the candidates behind a live document; a tombstone redirects to its survivor's members, else 404."""
        return _answer(document_service.list_members(document_id=document_id, locale=locale), suffix="/members")

    @get("/{document_id:uuid}/related", sync_to_thread=True)
    def list_related(
        self,
        document_related_service: DocumentRelatedService,
        locale: ResolvedLocale,
        document_id: UUID,
        limit: Annotated[int, Parameter(ge=1, le=50)] = 6,
    ) -> DocumentRelatedResponse | Redirect:
        """Return the siblings of a document as cards, most similar first; a tombstone redirects to its survivor, else 404."""
        return _answer(
            document_related_service.related_documents(document_id=document_id, locale=locale, limit=limit),
            suffix="/related",
        )
