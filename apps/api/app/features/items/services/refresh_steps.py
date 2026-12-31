"""The steps of a refresh of registry items, in the order they run: the category links, the names, the page texts (D4a) and the search texts (D4b)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.features.items.domain.categories import category_scores
from app.features.items.domain.page_texts import page_texts
from app.features.items.domain.refresh import NameQueue, RefreshStep, RefreshTally, SearchTexts, TextQueue
from app.features.items.repositories.categories import CategoryRepository
from app.features.items.repositories.category_paths import CategoryPathRepository
from app.features.items.services.item_page import ItemPageService
from app.shared.locale import DEFAULT_LOCALE
from app.shared.taxonomy.pvog_path import PvogCrosswalk


class CategoryStep:
    """Replace the registry category links of each item with the best score of each category over its paths."""

    def __init__(self, paths: CategoryPathRepository, links: CategoryRepository, crosswalk: PvogCrosswalk) -> None:
        """Bind the step to the path reads, the link writes and the PVOG crosswalk of the contract."""
        self._paths = paths
        self._links = links
        self._crosswalk = crosswalk

    def run(self, item_ids: Sequence[UUID]) -> RefreshTally:
        """Write the links of every item and count the rows that changed."""
        changed = sum(self._links.replace_registry_links(item_id, self._scores(item_id)) for item_id in item_ids)
        return RefreshTally(categories=changed)

    def _scores(self, item_id: UUID) -> dict[str, float]:
        """Return the category scores of the stored paths of ``item_id``."""
        return category_scores(self._paths.paths_of(item_id), self._crosswalk)


class NameStep:
    """Queue the German name of each registry item for translation in every target locale."""

    def __init__(self, names: NameQueue) -> None:
        """Bind the step to the queue of document names."""
        self._names = names

    def run(self, item_ids: Sequence[UUID]) -> RefreshTally:
        """Queue the name of every item and count the tasks that changed."""
        return RefreshTally(translation_tasks=sum(self._names.enqueue_document(item_id) for item_id in item_ids))


class PageTextStep:
    """Queue the German texts of each item page for translation: its needs, its services and every used-for line."""

    def __init__(self, pages: ItemPageService, texts: TextQueue) -> None:
        """Bind the step to the item page reads and to the queue of German texts."""
        self._pages = pages
        self._texts = texts

    def run(self, item_ids: Sequence[UUID]) -> RefreshTally:
        """Queue the texts of every page and count the tasks that changed."""
        queued = sum(self._texts.enqueue_evidence(self._page_texts(item_id)) for item_id in item_ids)
        return RefreshTally(translation_tasks=queued)

    def _page_texts(self, item_id: UUID) -> list[str]:
        """Return the German texts of the page of ``item_id``, with every used-for window; none when it has no page."""
        page = self._pages.page(item_id, locale=DEFAULT_LOCALE)
        if page is None:
            return []
        return page_texts(page, self._pages.all_used_for(item_id))


class SearchTextStep:
    """Write the search text of each registry item, in each locale its name has, once its names and texts are queued."""

    def __init__(self, search_texts: SearchTexts) -> None:
        """Bind the step to the writer of the search texts."""
        self._search_texts = search_texts

    def run(self, item_ids: Sequence[UUID]) -> RefreshTally:
        """Write the search texts of the items whose text changed and count the rows."""
        return RefreshTally(search_texts=self._search_texts.refresh_items(item_ids))


@dataclass(frozen=True, slots=True)
class RefreshSteps:
    """The steps of a refresh, grouped for injection; :meth:`in_order` gives them in the order they run."""

    categories: CategoryStep
    names: NameStep
    texts: PageTextStep
    search: SearchTextStep

    def in_order(self) -> tuple[RefreshStep, ...]:
        """Return the steps in the order they run: the categories, the names, the page texts, then the search texts."""
        return (self.categories, self.names, self.texts, self.search)
