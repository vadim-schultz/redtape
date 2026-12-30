"""Failures of the PVOG Suchdienst client and of the mapping of its rows."""

from __future__ import annotations


class PvogMappingError(ValueError):
    """Row cannot be mapped to a catalogue batch item."""


class PvogClientError(RuntimeError):
    """PVOG Suchdienst request failed."""
