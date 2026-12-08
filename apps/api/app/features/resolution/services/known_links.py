"""Known links from the seed: must-link aliases name a document key, and cannot-link pairs keep keys apart."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from app.features.resolution.domain.names import NameKey, UnresolvableName, name_key
from app.features.resolution.domain.seed import MustLink, ResolutionSeed

SEED_PATH: Final = Path(__file__).resolve().parents[1] / "data" / "seed_v1.json"
"""The committed seed of version 1, built from the D0 gold labels."""

_NO_PAIRS: Final[frozenset[frozenset[str]]] = frozenset()


class KnownLinks:
    """The seed links, indexed for the resolver by normalised alias and by unordered key pair."""

    def __init__(self, must_link: Mapping[str, str], cannot_link: frozenset[frozenset[str]]) -> None:
        """Index the must-link keys by normalised alias, and the cannot-link pairs as unordered sets."""
        self._must_link = dict(must_link)
        self._cannot_link = cannot_link

    @classmethod
    def from_seed(cls, seed: ResolutionSeed) -> KnownLinks:
        """Index the must-link aliases and the cannot-link pairs of ``seed``."""
        return cls(
            must_link=_must_link_index(seed.must_link),
            cannot_link=frozenset(frozenset((pair.left, pair.right)) for pair in seed.cannot_link),
        )

    @classmethod
    def empty(cls) -> KnownLinks:
        """Return links with no must-link and no cannot-link pair."""
        return cls(must_link={}, cannot_link=_NO_PAIRS)

    def key_for(self, name: NameKey) -> str | None:
        """Return the document key of the must-link alias that ``name`` matches, or None."""
        return self._must_link.get(name.value)

    def cannot_link(self, left: str, right: str) -> bool:
        """Return whether the seed says the two document keys must never share a document."""
        return left != right and frozenset((left, right)) in self._cannot_link


def _must_link_index(links: Iterable[MustLink]) -> dict[str, str]:
    """Map each must-link alias, normalised the way the resolver normalises names, to its document key."""
    index: dict[str, str] = {}
    for link in links:
        name = name_key(link.alias)
        if not isinstance(name, UnresolvableName):
            index[name.value] = link.document_key
    return index


class SeedMetadata(BaseModel):
    """Where the seed came from, and how far its labels are verified. The owner has not verified version 1 (O-1)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    label_status: Literal["unverified", "verified"]
    labelled_rows: int
    excluded_labels: dict[str, int]
    cannot_link_rule: str


class SeedFile(BaseModel):
    """The seed file: its metadata beside the seed, which the seed model validates on its own."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metadata: SeedMetadata
    seed: ResolutionSeed


def load_seed(path: Path = SEED_PATH) -> ResolutionSeed:
    """Return the seed stored at ``path``, validated against :class:`ResolutionSeed`."""
    return SeedFile.model_validate_json(path.read_text(encoding="utf8")).seed
