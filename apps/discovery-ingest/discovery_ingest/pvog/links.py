"""Link rules of a PVOG row: which link URI may be stored as the portal URL of a catalogue row."""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from urllib.parse import urlsplit

from discovery_ingest.worker.addresses import is_public_address

PORTAL_URL_MAX_LENGTH = 500
"""The longest portal URL a catalogue row keeps; ``CatalogueBatchItem.portal_url`` refuses a longer one."""
WEB_SCHEMES = frozenset({"http", "https"})


def first_usable_link(uris: Iterable[str | None]) -> str | None:
    """Return the first URI of ``uris`` that :func:`is_usable_link` accepts, or ``None``."""
    return next((uri for uri in uris if uri is not None and is_usable_link(uri)), None)


def is_usable_link(uri: str) -> bool:
    """Return whether ``uri`` may be a portal URL: at most 500 characters, an http or https scheme, and a host.

    A host is usable when it is an IP address that is public, or a name with a dot. No name is resolved.
    """
    if len(uri) > PORTAL_URL_MAX_LENGTH:
        return False
    try:
        parts = urlsplit(uri)
        host = parts.hostname
    except ValueError:
        return False
    return parts.scheme in WEB_SCHEMES and host is not None and _host_is_usable(host)


def _host_is_usable(host: str) -> bool:
    """Return whether ``host`` is a public IP address, or a name that has a dot and is not an IP address."""
    if _is_ip_literal(host):
        return is_public_address(host)
    return "." in host


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True
