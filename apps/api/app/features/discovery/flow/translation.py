"""The translation section of the flow: the coverage the translation admin read serves, in the flow's form."""

from __future__ import annotations

from app.schema.discovery.flow import FlowTranslationRead
from app.schema.translation.admin import TranslationCoverageResponse


def translation_read(coverage: TranslationCoverageResponse) -> FlowTranslationRead:
    """Return the flow form of ``coverage``, with the same denominators and the same per-locale counts."""
    return FlowTranslationRead(
        denominator=coverage.denominator,
        snapshot_denominator=coverage.snapshot_denominator,
        locales=coverage.locales,
    )
