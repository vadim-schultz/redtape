"""Known links from the seed: must-link aliases name a document key, and cannot-link pairs keep keys apart."""

from __future__ import annotations

from app.features.resolution.domain.names import NameKey
from app.features.resolution.domain.seed import ResolutionSeed


class KnownLinks:
    """The seed links, indexed for the resolver. Placeholder until the implementation lands."""

    @classmethod
    def from_seed(cls, seed: ResolutionSeed) -> KnownLinks:
        """Index the must-link aliases and the cannot-link pairs of ``seed``."""
        raise NotImplementedError

    @classmethod
    def empty(cls) -> KnownLinks:
        """Return links with no must-link and no cannot-link pair."""
        return cls()

    def key_for(self, name: NameKey) -> str | None:
        """Return the document key of the must-link alias that ``name`` matches, or None."""
        raise NotImplementedError

    def cannot_link(self, left: str, right: str) -> bool:
        """Return whether the seed says the two document keys must never share a document."""
        raise NotImplementedError
