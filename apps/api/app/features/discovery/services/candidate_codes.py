"""Keep the taxonomy codes a batch names and count the ones the vocabulary lacks."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.features.taxonomy.service import TaxonomyService
from app.schema.discovery.candidates import CandidateMentionItem


@dataclass(frozen=True, slots=True)
class ItemCodes:
    """The codes of one item that exist in the vocabulary, and how many were dropped."""

    category_codes: list[str] | None
    dropped: int


@dataclass(frozen=True, slots=True)
class CodeVocabulary:
    """The canonical category codes of one batch that the taxonomy knows."""

    categories: set[str]

    @classmethod
    def for_codes(cls, codes: Iterable[str], taxonomy: TaxonomyService) -> CodeVocabulary:
        """Look ``codes`` up in the taxonomy once."""
        return cls(taxonomy.known_category_codes(codes))

    @classmethod
    def for_items(cls, items: list[CandidateMentionItem], taxonomy: TaxonomyService) -> CodeVocabulary:
        """Look the codes of every item up once for the whole batch."""
        return cls.for_codes((code for item in items for code in item.category_codes or []), taxonomy)

    def keep(self, codes: Sequence[str]) -> tuple[list[str], int]:
        """Return the codes the vocabulary knows, in order, and how many it does not."""
        kept = [code for code in codes if code in self.categories]
        return kept, len(codes) - len(kept)

    def filter(self, item: CandidateMentionItem) -> ItemCodes:
        """Return ``item``'s known codes; unknown ones are dropped and counted."""
        if item.category_codes is None:
            return ItemCodes(None, 0)
        kept, dropped = self.keep(item.category_codes)
        return ItemCodes(kept, dropped)
