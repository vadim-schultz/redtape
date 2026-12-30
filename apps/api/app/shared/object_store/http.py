"""Litestar mapping of object store availability errors to HTTP 503."""

from __future__ import annotations

import logging
from typing import Annotated

from litestar import Request, Response
from litestar.exceptions import HTTPException
from litestar.exceptions.responses import create_exception_response
from litestar.params import Dependency
from litestar.status_codes import HTTP_503_SERVICE_UNAVAILABLE
from litestar.types import ExceptionHandlersMap

from app.shared.object_store.errors import (
    ObjectContentInvalidError,
    ObjectNotFoundError,
    ObjectStoreUnavailableError,
)
from app.shared.object_store.port import ObjectStore

logger = logging.getLogger(__name__)
MISSING_BLOB_DETAIL = "Stored content is temporarily unavailable"
"""The body of a 503 for a missing blob: the same answer as an outage, with no key or storage detail (D-43)."""

InjectedObjectStore = Annotated[ObjectStore | None, Dependency(skip_validation=True)]
"""The ``object_store`` dependency as a handler or provider parameter; Litestar cannot validate a plain Protocol."""


def _unavailable_is_503(request: Request, exc: ObjectStoreUnavailableError) -> Response:
    error = HTTPException(status_code=HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return create_exception_response(request, error)


def _missing_is_503(request: Request, exc: ObjectNotFoundError) -> Response:
    """Answer 503 for a pointer whose blob is gone, and log the key server-side; the body names no key (D-43)."""
    logger.error("static blob missing: %s", exc)
    error = HTTPException(status_code=HTTP_503_SERVICE_UNAVAILABLE, detail=MISSING_BLOB_DETAIL)
    return create_exception_response(request, error)


def _invalid_is_503(request: Request, exc: ObjectContentInvalidError) -> Response:
    """Answer 503 for an object whose body is not its content, and log the key server-side; the body names no key (D-54)."""
    logger.error("static blob invalid: %s", exc)
    error = HTTPException(status_code=HTTP_503_SERVICE_UNAVAILABLE, detail=MISSING_BLOB_DETAIL)
    return create_exception_response(request, error)


object_store_exception_handlers: ExceptionHandlersMap = {
    ObjectStoreUnavailableError: _unavailable_is_503,
    ObjectNotFoundError: _missing_is_503,
    ObjectContentInvalidError: _invalid_is_503,
}
