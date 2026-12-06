"""Litestar routers for discovery machine and admin APIs."""

from __future__ import annotations

from litestar import Request, Response, Router
from litestar.exceptions import HTTPException, ValidationException
from litestar.exceptions.responses import create_exception_response
from litestar.status_codes import (
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
    HTTP_413_REQUEST_ENTITY_TOO_LARGE,
    HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_507_INSUFFICIENT_STORAGE,
)
from litestar.types import ExceptionHandler, ExceptionHandlersMap

from app.features.discovery.controllers.admin import DiscoveryAdminController
from app.features.discovery.controllers.artifact_machine import DiscoveryArtifactMachineController
from app.features.discovery.controllers.budget import DiscoveryBudgetMachineController
from app.features.discovery.controllers.candidate_machine import DiscoveryCandidateMachineController
from app.features.discovery.controllers.machine_ingest import DiscoveryMachineIngestController
from app.features.discovery.controllers.machine_reads import DiscoveryMachineReadController
from app.features.discovery.controllers.machine_tasks import DiscoveryMachineTaskController
from app.features.discovery.controllers.taxonomy_machine import DiscoveryTaxonomyMachineController
from app.features.discovery.dependencies import router_dependencies
from app.features.discovery.domain.errors import (
    ArtifactTooLargeError,
    DiscoveryError,
    DiscoveryNotFoundError,
    InvalidDiscoveryInputError,
    StorageCapExceededError,
    TaskNotClaimedError,
    UnsupportedArtifactTypeError,
)
from app.features.search.domain.errors import TaskNotOwnedError
from app.features.search.router import embedding_machine_router
from app.features.translation.router import snapshot_machine_router, translation_machine_router


def _invalid_payload_is_422(request: Request, exc: ValidationException) -> Response:
    exc.status_code = HTTP_422_UNPROCESSABLE_ENTITY
    return create_exception_response(request, exc)


def _not_found_is_404(request: Request, exc: DiscoveryNotFoundError) -> Response:
    return create_exception_response(request, HTTPException(status_code=HTTP_404_NOT_FOUND, detail=str(exc)))


def _invalid_input_is_422(request: Request, exc: InvalidDiscoveryInputError) -> Response:
    error = HTTPException(status_code=HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return create_exception_response(request, error)


def _answers_with(status_code: int) -> ExceptionHandler[DiscoveryError]:
    """Build a handler that answers a domain error with ``status_code`` and its message."""

    def handler(request: Request, exc: DiscoveryError) -> Response:
        error = HTTPException(status_code=status_code, detail=str(exc))
        return create_exception_response(request, error)

    return handler


DISCOVERY_ERROR_HANDLERS: ExceptionHandlersMap = {
    ArtifactTooLargeError: _answers_with(HTTP_413_REQUEST_ENTITY_TOO_LARGE),
    UnsupportedArtifactTypeError: _answers_with(HTTP_415_UNSUPPORTED_MEDIA_TYPE),
    StorageCapExceededError: _answers_with(HTTP_507_INSUFFICIENT_STORAGE),
    TaskNotClaimedError: _answers_with(HTTP_409_CONFLICT),
    TaskNotOwnedError: _answers_with(HTTP_409_CONFLICT),
    DiscoveryNotFoundError: _not_found_is_404,
    InvalidDiscoveryInputError: _invalid_input_is_422,
    ValidationException: _invalid_payload_is_422,
}

discovery_admin_router = Router(
    path="/api/v1/discovery/admin",
    route_handlers=[DiscoveryAdminController],
    dependencies=router_dependencies,
    exception_handlers=DISCOVERY_ERROR_HANDLERS,
    tags=["discovery-admin"],
)

discovery_machine_router = Router(
    path="/api/v1/discovery/machine",
    route_handlers=[
        DiscoveryMachineIngestController,
        DiscoveryMachineTaskController,
        DiscoveryMachineReadController,
        DiscoveryCandidateMachineController,
        DiscoveryArtifactMachineController,
        DiscoveryBudgetMachineController,
        DiscoveryTaxonomyMachineController,
        embedding_machine_router,
        translation_machine_router,
        snapshot_machine_router,
    ],
    dependencies=router_dependencies,
    exception_handlers=DISCOVERY_ERROR_HANDLERS,
    tags=["discovery-machine"],
)
