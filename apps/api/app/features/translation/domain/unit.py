"""The translation unit of a candidate: the German title and the card description, and the hash that marks it stale."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.config import settings
from app.features.translation.domain.source_hash import evidence_key, source_hash
from app.shared.locale import DEFAULT_LOCALE


def german_title(title_i18n: Mapping[str, str] | None) -> str:
    """Return the trimmed German title of a candidate, or ``""`` when it has none."""
    return (title_i18n or {}).get(DEFAULT_LOCALE, "").strip()


def _stored_summary(summary_i18n: Mapping[str, str] | None) -> str:
    """Return the trimmed German summary of a document, or ``""`` when it has none."""
    return (summary_i18n or {}).get(DEFAULT_LOCALE, "").strip()


@dataclass(frozen=True, slots=True)
class TranslationUnit:
    """The two German fields a card shows; they are the only text that is translated.

    An evidence text is a unit with no title, and its hash is the SHA-256 of the text, not a recipe hash.
    """

    title: str
    description: str
    evidence_sha256: str | None = None

    @classmethod
    def of_card(cls, title_i18n: Mapping[str, str] | None, description: str | None) -> TranslationUnit:
        """Return the unit of a card: its German title and its description as shown, empty without one."""
        return cls(german_title(title_i18n), description or "")

    @classmethod
    def of_evidence(cls, text: str) -> TranslationUnit:
        """Return the unit of a German evidence text: no title, the text as the description, keyed by its SHA-256."""
        return cls("", text, evidence_sha256=evidence_key(text))

    @classmethod
    def of_summary(
        cls, title_i18n: Mapping[str, str] | None, summary_i18n: Mapping[str, str] | None
    ) -> TranslationUnit | None:
        """Return the unit of a document's stored German summary, under its German title; ``None`` when it has no summary."""
        summary = _stored_summary(summary_i18n)
        return cls(german_title(title_i18n), summary) if summary else None

    @property
    def source_hash(self) -> str:
        """Return the hash of this unit: the SHA-256 of an evidence text, else the recipe hash of the card unit.

        A stored translation at another hash is stale.
        """
        if self.evidence_sha256 is not None:
            return self.evidence_sha256
        return source_hash(self.title, self.description, recipe_version=settings.translation_unit_recipe_version)

    def is_stale(self, indexed_hash: str) -> bool:
        """Return whether a translation made from the unit hashed ``indexed_hash`` no longer matches this unit."""
        return indexed_hash != self.source_hash
