"""Deterministic grounding: keep only what quotes the page and fits the vocabulary."""

from __future__ import annotations

from discovery_ingest.extract.clean import CleanPage
from discovery_ingest.extract.llm.ground_codes import keep_codes
from discovery_ingest.extract.llm.ground_names import keep_names
from discovery_ingest.extract.llm.ground_repair import repair_all
from discovery_ingest.extract.llm.ground_rules import ground_url, keep_dependencies, keep_quoted
from discovery_ingest.extract.llm.ground_state import Diagnostics, Grounded, Tally
from discovery_ingest.extract.llm.normalise import normalise
from discovery_ingest.extract.llm.schema import MAX_CATEGORY_CODES, DocumentItem, PageExtraction
from discovery_ingest.extract.llm.taxonomy import Taxonomy

NON_PROCEDURE_KINDS = frozenset({"login_or_error", "other"})
PROCEDURE_KINDS = frozenset({"service", "form"})

__all__ = ["Diagnostics", "Grounded", "ground"]


def _documents(extraction: PageExtraction, clean_page: CleanPage, haystack: str, tally: Tally) -> list[DocumentItem]:
    quoted = keep_quoted(repair_all(extraction.documents, tally), haystack, "quote", tally)
    return keep_names([ground_url(item, clean_page.links, tally) for item in quoted], tally)


def _page_categories(extraction: PageExtraction, vocab: Taxonomy, tally: Tally) -> tuple[str, ...]:
    """Return the canonical codes a procedure page states; any other page kind states none."""
    if extraction.page_kind not in PROCEDURE_KINDS:
        return ()
    return keep_codes(extraction.category_codes, vocab.category_codes, MAX_CATEGORY_CODES, tally)


def _mention_categories(page_codes: tuple[str, ...], documents: list[DocumentItem]) -> tuple[str, ...]:
    """Return the codes a document mention carries; a page that kept no document carries none."""
    return page_codes if documents else ()


def ground(extraction: PageExtraction, clean_page: CleanPage, vocab: Taxonomy) -> Grounded:
    """Return the documents, dependencies and codes of ``extraction`` that ``clean_page`` and ``vocab`` support."""
    tally = Tally()
    if extraction.page_kind in NON_PROCEDURE_KINDS:
        return Grounded((), (), (), tally.freeze(extraction.page_kind))
    haystack = normalise(clean_page.text)
    documents = _documents(extraction, clean_page, haystack, tally)
    dependencies = keep_dependencies(repair_all(extraction.dependencies, tally), documents, haystack, tally)
    page_codes = _page_categories(extraction, vocab, tally)
    categories = _mention_categories(page_codes, documents)
    return Grounded(tuple(documents), tuple(dependencies), categories, tally.freeze(extraction.page_kind), page_codes)
