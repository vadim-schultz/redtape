"""The source link of a service: its portal address when that is a public http or https address, else none (D3a)."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

_SCHEMES: frozenset[str] = frozenset({"http", "https"})


def public_source_url(url: str | None) -> str | None:
    """Return ``url`` when it is a public http or https address whose host has a dot, else ``None``.

    A host that is an IP address must be a global address. Placeholders such as ``http://portal/x`` and
    ``http://Nein`` have no dot and so give no link.
    """
    if url is None:
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host = parts.hostname
    if parts.scheme not in _SCHEMES or host is None or "." not in host or not _public_host(host):
        return None
    return url


def _public_host(host: str) -> bool:
    """Return whether ``host`` is a name, or an IP address that is global."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return address.is_global
