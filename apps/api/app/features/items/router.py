"""The item registry machine router, mounted under the discovery machine prefix."""

from __future__ import annotations

from litestar import Router

from app.features.auth.dependencies import router_dependencies as auth_dependencies
from app.features.discovery.router import DISCOVERY_ERROR_HANDLERS
from app.features.items.controller import ItemsMachineController
from app.features.items.dependencies import items_dependencies

items_machine_router = Router(
    path="/api/v1/discovery/machine/items",
    route_handlers=[ItemsMachineController],
    dependencies={**auth_dependencies, **items_dependencies},
    exception_handlers=DISCOVERY_ERROR_HANDLERS,
    tags=["items-machine"],
)
