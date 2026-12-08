"""Ports the resolution repositories need from other features, declared here so the repositories import none of them."""

from __future__ import annotations

from typing import Protocol

from sqlalchemy.orm import Session


class VectorScanSetup(Protocol):
    """Set how the vector leg of the current transaction scans the candidate embedding index."""

    def __call__(self, session: Session, *, index_enabled: bool) -> None:
        """Apply the scan settings to ``session`` for its current transaction."""
