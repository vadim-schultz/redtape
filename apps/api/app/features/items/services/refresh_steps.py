"""The steps of a refresh: the category links of each registry item (D4a)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.features.items.domain.categories import category_scores
from app.features.items.domain.refresh import RefreshTally
from app.features.items.repositories.categories import CategoryRepository
from app.features.items.repositories.category_paths import CategoryPathRepository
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
