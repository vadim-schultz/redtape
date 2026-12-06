"""Route guard: machine routes that create rows answer 507 while the database is above its soft limit."""

from __future__ import annotations

import anyio
from litestar.connection import ASGIConnection
from litestar.exceptions import HTTPException
from litestar.handlers.base import BaseRouteHandler
from litestar.status_codes import HTTP_507_INSUFFICIENT_STORAGE

from app.features.discovery.services.database_headroom import SOFT_LIMIT_DETAIL, DatabaseSoftLimitError, db_headroom


async def require_db_headroom(_: ASGIConnection, __: BaseRouteHandler) -> None:
    """Guard: answer 507 ``database_soft_limit`` while the database is above its soft limit."""
    try:
        await anyio.to_thread.run_sync(db_headroom.ensure_room)
    except DatabaseSoftLimitError as err:
        raise HTTPException(status_code=HTTP_507_INSUFFICIENT_STORAGE, detail=SOFT_LIMIT_DETAIL) from err


DB_WRITE_GUARDS = [require_db_headroom]
"""Attached to every machine route that creates rows; discovery settle routes (complete, fail, release, claim) stay exempt.

The embedding routes guard ``claim`` and ``complete`` (they write rows) and leave ``fail``, ``release`` and ``summary`` open.
"""
