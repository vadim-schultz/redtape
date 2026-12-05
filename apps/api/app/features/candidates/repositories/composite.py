"""The session-bound repository of the public candidate view."""

from __future__ import annotations

from app.features.candidates.repositories.card_repository import CardRepository
from app.features.candidates.repositories.descriptions import DescriptionRepository
from app.features.candidates.repositories.screenshots import ScreenshotRepository
from app.features.candidates.repositories.tag_scores import TagScoreRepository
from app.features.candidates.repositories.translations import TranslationIndexRepository
from app.features.discovery.repositories import CandidateListingRepository, CompletenessRepository, EdgeRepository


class PublicCandidateRepository(
    CardRepository,
    DescriptionRepository,
    ScreenshotRepository,
    TagScoreRepository,
    TranslationIndexRepository,
    CandidateListingRepository,
    CompletenessRepository,
    EdgeRepository,
):
    """Cards, descriptions and screenshots of the public view, plus the discovery reads it reuses."""
