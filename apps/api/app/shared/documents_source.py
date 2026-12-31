"""The documents source: which rows the public documents routes serve (D3a, step 5)."""

from __future__ import annotations

from enum import StrEnum


class DocumentsSource(StrEnum):
    """``resolved`` serves the resolved and the suggestion documents; ``registry`` serves the registry items only."""

    RESOLVED = "resolved"
    REGISTRY = "registry"
