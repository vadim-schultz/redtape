"""The translation section of the flow: per-locale card and snapshot coverage, in the flow's form."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from app.config import settings
from app.features.translation.repository import TranslationRepository
from app.features.translation.snapshot_repository import SnapshotRepository
from app.schema.discovery.flow import FlowTranslationRead
from app.schema.translation.admin import SnapshotLocaleCoverage, TranslationCoverageResponse, TranslationLocaleCoverage
from app.schema.translation.machine import TranslationLocaleSummary
from app.schema.translation.snapshot_machine import SnapshotLocaleSummary


class Denominators(NamedTuple):
    """What the counts are measured against: candidates with a German card, and procedure pages with a snapshot."""

    cards: int
    snapshots: int


def translation_coverage(session: Session, now: datetime) -> TranslationCoverageResponse:
    """Count, per configured target locale, the card and snapshot translations as of ``now``; write nothing."""
    locales = settings.translation_target_locale_codes
    index = TranslationRepository(session)
    snapshots = SnapshotRepository(session)
    cards = index.summary(locales, now)
    snapshot_summaries = snapshots.summary(locales, now)
    denominators = Denominators(index.german_candidate_count(), index.snapshot_page_count())
    return coverage_of(cards, snapshot_summaries, denominators)


def coverage_of(
    summaries: Sequence[TranslationLocaleSummary],
    snapshots: Sequence[SnapshotLocaleSummary],
    denominators: Denominators,
) -> TranslationCoverageResponse:
    """Shape the counts of each locale, in the order given, with the candidates and pages they are counted against."""
    by_locale = {each.locale: each for each in snapshots}
    return TranslationCoverageResponse(
        denominator=denominators.cards,
        snapshot_denominator=denominators.snapshots,
        locales=[_locale_of(each, by_locale[each.locale]) for each in summaries],
    )


def translation_read(coverage: TranslationCoverageResponse) -> FlowTranslationRead:
    """Return the flow form of ``coverage``, with the same denominators and the same per-locale counts."""
    return FlowTranslationRead(
        denominator=coverage.denominator,
        snapshot_denominator=coverage.snapshot_denominator,
        locales=coverage.locales,
    )


def _locale_of(summary: TranslationLocaleSummary, snapshot: SnapshotLocaleSummary) -> TranslationLocaleCoverage:
    return TranslationLocaleCoverage(
        locale=summary.locale,
        translated=summary.translated,
        stale=summary.stale,
        pending=summary.pending_ready,
        claimed=summary.claimed,
        failed=summary.failed,
        snapshot=_snapshot_of(snapshot),
    )


def _snapshot_of(summary: SnapshotLocaleSummary) -> SnapshotLocaleCoverage:
    return SnapshotLocaleCoverage(
        translated=summary.translated,
        skipped=summary.skipped,
        stale=summary.stale,
        pending=summary.pending_ready,
        failed=summary.failed,
    )
