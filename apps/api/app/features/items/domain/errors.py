"""Domain errors of the item registry: a link decision from a linker version the API does not approve (I4)."""

from __future__ import annotations

from app.features.discovery.domain.errors import DiscoveryError


class LinkerNotApprovedError(DiscoveryError):
    """The linker version of a decision is not the one the API approves, so no decision is stored."""

    def __init__(self) -> None:
        """Build the error with its fixed message."""
        super().__init__("the linker version is not approved")
