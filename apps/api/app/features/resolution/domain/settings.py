"""The signal weights of a document-resolution pair score, taken from the resolution settings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings


@dataclass(frozen=True, slots=True)
class ResolutionSettings:
    """The weight of each pair signal. A score divides by the weights of the signals that are present."""

    weight_title: float
    weight_member: float
    weight_category: float
    weight_edge: float
    weight_jurisdiction: float
    weight_url: float

    @classmethod
    def from_settings(cls, source: Settings) -> ResolutionSettings:
        """Return the weights that ``source`` holds."""
        return cls(
            weight_title=source.resolution_weight_title,
            weight_member=source.resolution_weight_member,
            weight_category=source.resolution_weight_category,
            weight_edge=source.resolution_weight_edge,
            weight_jurisdiction=source.resolution_weight_jurisdiction,
            weight_url=source.resolution_weight_url,
        )
