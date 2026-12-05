"""Per-locale card and snapshot translation counts, read for the discovery flow; the module writes nothing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.features.translation.repositories.snapshot import SnapshotRepository
from app.features.translation.repositories.translation import TranslationRepository
from app.schema.translation.machine import TranslationLocaleSummary
from app.schema.translation.snapshot_machine import SnapshotLocaleSummary


@dataclass(frozen=True, slots=True)
class CoverageCounts:
    """The counts of every configured locale, with the candidates and pages they are measured against."""

    cards: list[TranslationLocaleSummary]
    snapshots: list[SnapshotLocaleSummary]
    card_denominator: int
    snapshot_denominator: int


def read_coverage(session: Session, now: datetime) -> CoverageCounts:
    """Count each configured locale's card and snapshot translations as of ``now``."""
    locales = settings.translation_target_locale_codes
    index = TranslationRepository(session)
    snapshots = SnapshotRepository(session)
    cards = index.summary(locales, now)
    snapshot_summaries = snapshots.summary(locales, now)
    return CoverageCounts(
        cards=cards,
        snapshots=snapshot_summaries,
        card_denominator=index.german_candidate_count(),
        snapshot_denominator=index.snapshot_page_count(),
    )
