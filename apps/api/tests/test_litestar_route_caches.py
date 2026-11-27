"""Litestar route caches: a request fills them, and the release helper empties them."""

from __future__ import annotations

from litestar import Litestar, get
from litestar._asgi.asgi_router import ASGIRouter
from litestar._asgi.routing_trie.traversal import parse_path_params
from litestar.testing import TestClient

from litestar_route_caches import release_route_caches


@get("/items/{item_id:int}")
async def read_item(item_id: int) -> dict[str, int]:
    """Echo the item id from the path."""
    return {"item_id": item_id}


def test_release_clears_the_routing_caches() -> None:
    """route caches · happy: one request fills both caches; release_route_caches() empties them."""
    app = Litestar(route_handlers=[read_item])
    with TestClient(app) as client:
        assert client.get("/items/7").status_code == 200

    assert ASGIRouter.handle_routing.cache_info().currsize > 0
    assert parse_path_params.cache_info().currsize > 0

    release_route_caches()

    assert ASGIRouter.handle_routing.cache_info().currsize == 0
    assert parse_path_params.cache_info().currsize == 0
