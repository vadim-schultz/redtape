"""Apply the stored translations to a built item page: the page is built in German, and each line gets its translation (D4a, step 4)."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Protocol

from app.schema.items.page import ItemEvidence, ItemEvidenceTranslation, ItemLine, ItemPage, ItemService


class TranslationLookup(Protocol):
    """Read the stored translations of German texts in one locale, keyed by the German text."""

    def translations_of(self, texts: Collection[str], locale: str) -> dict[str, str]:
        """Return the translation into ``locale`` of each of ``texts`` that has one; the others are absent."""


def translated_page(page: ItemPage, translations: Mapping[str, str]) -> ItemPage:
    """Return ``page`` with the translation of each need, used-for line and service title that has one."""
    return page.model_copy(
        update={
            "needs": translated_lines(page.needs, translations),
            "used_for": translated_lines(page.used_for, translations),
            "services": [_service(service, translations) for service in page.services],
        }
    )


def translated_lines(lines: Sequence[ItemLine], translations: Mapping[str, str]) -> list[ItemLine]:
    """Return ``lines`` with each evidence carrying its translation; the German text and the source links stay."""
    return [
        line.model_copy(update={"evidence": [_evidence(item, translations) for item in line.evidence]})
        for line in lines
    ]


def _evidence(evidence: ItemEvidence, translations: Mapping[str, str]) -> ItemEvidence:
    """Return ``evidence`` with its translation, or with none when its German text has no translation."""
    text = translations.get(evidence.text)
    if text is None:
        return evidence
    translation = ItemEvidenceTranslation(
        text=text,
        condition=translations.get(evidence.condition) if evidence.condition else None,
        service_title=translations.get(evidence.service_title),
    )
    return evidence.model_copy(update={"translation": translation})


def _service(service: ItemService, translations: Mapping[str, str]) -> ItemService:
    """Return ``service`` with its translated title, or with none when its German title has no translation."""
    return service.model_copy(update={"title_translated": translations.get(service.title)})
