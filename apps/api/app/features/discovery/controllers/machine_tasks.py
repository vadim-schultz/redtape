"""Machine HTTP handlers that enqueue, lease, settle and requeue discovery tasks."""

from __future__ import annotations

from uuid import UUID

from litestar import Controller, Response, post
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED

from app.features.auth.domain.principal import MachinePrincipal
from app.features.discovery.controllers.database_headroom import DB_WRITE_GUARDS
from app.features.discovery.controllers.guards import require_discovery_machine
from app.features.discovery.services.machine import DiscoveryMachineService
from app.schema.discovery.machine import (
    FetchLogAppendRequest,
    FetchLogAppendResponse,
    TaskClaimRequest,
    TaskClaimResponse,
    TaskCompleteRequest,
    TaskCompleteResponse,
    TaskEnqueueRequest,
    TaskEnqueueResponse,
    TaskFailRequest,
    TaskFailResponse,
    TaskReleaseRequest,
    TaskReleaseResponse,
    TaskRequeueRequest,
    TaskRequeueResponse,
    TaskSupersededRequest,
    TaskSupersededResponse,
)


class DiscoveryMachineTaskController(Controller):
    """Machine workers enqueue tasks, lease them, and settle or requeue them."""

    path = "/"
    guards = [require_discovery_machine]

    @post("/tasks", sync_to_thread=True, status_code=HTTP_201_CREATED, guards=DB_WRITE_GUARDS)
    def enqueue_task(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: TaskEnqueueRequest,
    ) -> Response[TaskEnqueueResponse]:
        """Enqueue a discovery task; a repeat enqueue answers 200 instead of 201."""
        result = discovery_machine_service.enqueue_task(data)
        return Response(result, status_code=HTTP_201_CREATED if result.created else HTTP_200_OK)

    @post("/tasks/claim", sync_to_thread=True, status_code=HTTP_200_OK)
    def claim_tasks(
        self,
        discovery_machine_service: DiscoveryMachineService,
        machine_principal: MachinePrincipal,
        data: TaskClaimRequest,
    ) -> TaskClaimResponse:
        """Lease pending tasks to the calling machine key for its next work."""
        return discovery_machine_service.claim_tasks(data, api_key=machine_principal.api_key)

    @post("/tasks/{task_id:uuid}/complete", sync_to_thread=True)
    def complete_task(
        self,
        discovery_machine_service: DiscoveryMachineService,
        task_id: UUID,
        data: TaskCompleteRequest | None = None,
    ) -> TaskCompleteResponse:
        """Mark a claimed task complete, optionally with a completion payload."""
        return discovery_machine_service.complete_task(task_id, data)

    @post("/tasks/{task_id:uuid}/release", sync_to_thread=True, status_code=HTTP_200_OK)
    def release_task(
        self,
        discovery_machine_service: DiscoveryMachineService,
        task_id: UUID,
        data: TaskReleaseRequest,
    ) -> TaskReleaseResponse:
        """Return a claimed task to the queue so another worker can claim it."""
        return discovery_machine_service.release_task(task_id, data)

    @post("/tasks/{task_id:uuid}/fail", sync_to_thread=True)
    def fail_task(
        self,
        discovery_machine_service: DiscoveryMachineService,
        task_id: UUID,
        data: TaskFailRequest,
    ) -> TaskFailResponse:
        """Record that a claimed task failed, with the reason from the request."""
        return discovery_machine_service.fail_task(task_id, data)

    @post("/tasks/requeue-transient", sync_to_thread=True, status_code=HTTP_200_OK)
    def requeue_transient_tasks(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: TaskRequeueRequest,
    ) -> TaskRequeueResponse:
        """Return failed transient tasks that are at least 24 h old to the queue; permanent failures are never touched."""
        return discovery_machine_service.requeue_transient(data)

    @post("/tasks/requeue-superseded", sync_to_thread=True, status_code=HTTP_200_OK)
    def requeue_superseded_tasks(
        self,
        discovery_machine_service: DiscoveryMachineService,
        data: TaskSupersededRequest,
    ) -> TaskSupersededResponse:
        """Re-pend completed tasks of a kind that completed under another input key, once per page, under ``input_key``.

        A page that already has a task under the key is left alone; ``dry_run`` counts the matches and changes nothing.
        """
        return discovery_machine_service.requeue_superseded(data)

    @post("/tasks/{task_id:uuid}/fetches", sync_to_thread=True, status_code=HTTP_201_CREATED, guards=DB_WRITE_GUARDS)
    def append_fetch_log(
        self,
        discovery_machine_service: DiscoveryMachineService,
        task_id: UUID,
        data: FetchLogAppendRequest,
    ) -> FetchLogAppendResponse:
        """Append one fetch-log entry to a task."""
        return discovery_machine_service.append_fetch_log(task_id, data)
