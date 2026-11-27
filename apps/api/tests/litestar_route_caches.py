"""Release the Litestar routing caches that keep each test's application alive."""

from __future__ import annotations

from litestar._asgi.asgi_router import ASGIRouter
from litestar._asgi.routing_trie.traversal import parse_path_params


def release_route_caches() -> None:
    """Clear the two ``lru_cache`` functions whose keys hold every Litestar app built so far."""
    ASGIRouter.handle_routing.cache_clear()
    parse_path_params.cache_clear()
