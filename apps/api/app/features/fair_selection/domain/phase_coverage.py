"""Bitmap coverage tracker for the locales of one document."""

from __future__ import annotations


class PhaseCoverage:
    """Tracks coverage bitmap for a document across locales.

    Uses a 64-bit integer bitmap where bit N represents locale N completion.
    Assumption: ≤64 locales.
    """

    def __init__(self, num_locales: int) -> None:
        """Initialize coverage tracker for a document.

        Args:
            num_locales: Number of locales (must be ≤ 64).
        """
        if num_locales > 64:
            raise ValueError("Coverage bitmap only supports ≤64 locales")
        self.num_locales = num_locales
        self.bitmap: int = 0

    def mark_complete(self, locale_index: int) -> None:
        """Mark a locale as complete.

        Args:
            locale_index: Zero-indexed locale position.
        """
        if not 0 <= locale_index < self.num_locales:
            raise ValueError(f"Locale index {locale_index} out of range [0, {self.num_locales})")
        self.bitmap |= 1 << locale_index

    def is_phase_complete(self) -> bool:
        """Check if all locales are complete (phase 1 → 2 trigger).

        Returns:
            True if all locales have been marked complete.
        """
        full_mask = (1 << self.num_locales) - 1
        return self.bitmap == full_mask
