"""The item registry machine router, mounted under the discovery machine prefix."""

from __future__ import annotations

from litestar import Request, Response, Router
from litestar.exceptions import HTTPException
from litestar.exceptions.responses import create_exception_response
from litestar.status_codes import HTTP_409_CONFLICT
from litestar.types import ExceptionHandlersMap

from app.features.auth.dependencies import router_dependencies as auth_dependencies
from app.features.discovery.router import DISCOVERY_ERROR_HANDLERS
from app.features.items.controller import ItemsMachineController
from app.features.items.dependencies import items_dependencies
from app.features.items.domain.errors import LinkerNotApprovedError
from app.features.items.embeddings_controller import ItemEmbeddingsController


def _linker_not_approved(request: Request, exc: LinkerNotApprovedError) -> Response:
    """Answer a decision from a version that is not approved with 409 (I4)."""
    return create_exception_response(request, HTTPException(status_code=HTTP_409_CONFLICT, detail=str(exc)))


ITEMS_ERROR_HANDLERS: ExceptionHandlersMap = {**DISCOVERY_ERROR_HANDLERS, LinkerNotApprovedError: _linker_not_approved}

items_machine_router = Router(
    path="/api/v1/discovery/machine/items",
    route_handlers=[ItemsMachineController, ItemEmbeddingsController],
    dependencies={**auth_dependencies, **items_dependencies},
    exception_handlers=ITEMS_ERROR_HANDLERS,
    tags=["items-machine"],
)
