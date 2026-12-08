"""HTTP endpoints for the read-only document catalog."""

from __future__ import annotations

from uuid import UUID

from litestar import Controller, get
from litestar.exceptions import HTTPException, NotFoundException
from litestar.response import Redirect
from litestar.status_codes import HTTP_307_TEMPORARY_REDIRECT

from app.features.documents.controllers.query import DocumentListQuery
from app.features.documents.services.document_lists import DocumentListService
from app.features.documents.services.documents import DocumentMoved, DocumentService
from app.features.taxonomy.service import TaxonomyCodeError
from app.schema.document.members import DocumentMemberListResponse
from app.schema.document.read import DocumentCardListResponse, DocumentDetail
from app.shared.locale import ResolvedLocale

DOCUMENTS_PATH = "/api/v1/documents"
"""The public path of the document catalog; the router mounts the controller here."""


def _redirect(moved: DocumentMoved, suffix: str = "") -> Redirect:
    """Return the 307 redirect to the survivor of a tombstone, ``suffix`` appended below the survivor's path."""
    return Redirect(path=f"{DOCUMENTS_PATH}/{moved.survivor_id}{suffix}", status_code=HTTP_307_TEMPORARY_REDIRECT)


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
        found = document_service.get_document_detail(
            document_id=document_id, locale=locale.code, enabled_locales=locale.enabled
        )
        if found is None:
            raise NotFoundException("Document not found")
        if isinstance(found, DocumentMoved):
            return _redirect(found)
        return found

    @get("/{document_id:uuid}/members", sync_to_thread=True)
    def list_members(
        self, document_service: DocumentService, locale: ResolvedLocale, document_id: UUID
    ) -> DocumentMemberListResponse | Redirect:
        """Return the candidates behind a live document; a tombstone redirects to its survivor's members, else 404."""
        members = document_service.list_members(document_id=document_id, locale=locale)
        if members is None:
            raise NotFoundException("Document not found")
        if isinstance(members, DocumentMoved):
            return _redirect(members, "/members")
        return members
