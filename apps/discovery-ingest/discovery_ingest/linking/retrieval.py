"""Candidate retrieval: the registry documents nearest to each alternative of an entry, merged per entry (D2, step 4)."""

from __future__ import annotations

import heapq
import itertools
import math
import operator
from array import array
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar
from uuid import UUID

from discovery_ingest.linking.split import split_alternatives

EMBED_CHARS = 2000
"""The characters of an alternative that are embedded; the probe embedded the same prefix."""
NEAREST = 10
"""Registry names per alternative, the ``top_k`` of the linker version."""

T = TypeVar("T")


class TextEmbedder(Protocol):
    """Embed each text as one vector, in the order given."""

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per text."""
        ...


@dataclass(frozen=True, slots=True)
class RegistryDocument:
    """One registry document item: its id and its German name."""

    id: UUID
    name: str


@dataclass(frozen=True, slots=True)
class Candidate:
    """One registry document offered for an entry, with its cosine similarity to the alternative that found it."""

    document_id: UUID
    name: str
    score: float


@dataclass(frozen=True, slots=True)
class _Indexed:
    """A registry document with its unit vector, so that a dot product is a cosine."""

    document: RegistryDocument
    vector: array[float]


class Retriever:
    """Rank the registry documents for each alternative of each entry, with one embedding call per batch."""

    def __init__(self, embedder: TextEmbedder, documents: Sequence[RegistryDocument]) -> None:
        """Keep the embedder and the registry; the names are embedded once, on the first use."""
        self._embedder = embedder
        self._documents = list(documents)
        self._index: list[_Indexed] | None = None

    def candidates_for(self, entries: Sequence[str]) -> list[list[Candidate]]:
        """Return the merged candidates of each entry, in the order of ``entries``; an empty registry embeds nothing."""
        alternatives = [split_alternatives(entry) for entry in entries]
        if not self._documents:
            return [[] for _ in entries]
        index = self._names()
        vectors = self._embed([part[:EMBED_CHARS] for parts in alternatives for part in parts])
        grouped = _regroup(vectors, [len(parts) for parts in alternatives])
        return [merge_candidates(nearest(vector, index) for vector in group) for group in grouped]

    def _names(self) -> list[_Indexed]:
        if self._index is None:
            vectors = self._embed([document.name for document in self._documents])
            self._index = [
                _Indexed(document, _unit(vector)) for document, vector in zip(self._documents, vectors, strict=True)
            ]
        return self._index

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embedder.embed_texts(texts) if texts else []


def nearest(query: Sequence[float], index: Sequence[_Indexed], k: int = NEAREST) -> list[Candidate]:
    """Return the ``k`` registry documents whose vectors are nearest to ``query``, best first."""
    unit = _unit(query)
    scored = ((_dot(unit, item.vector), item) for item in index)
    best = heapq.nlargest(k, scored, key=operator.itemgetter(0))
    return [Candidate(item.document.id, item.document.name, score) for score, item in best]


def merge_candidates(lists: Iterable[Sequence[Candidate]]) -> list[Candidate]:
    """Return each document once, with its best score, ordered by score and then by name."""
    best: dict[UUID, Candidate] = {}
    for candidate in itertools.chain.from_iterable(lists):
        _keep_better(best, candidate)
    return sorted(best.values(), key=_rank)


def _keep_better(best: dict[UUID, Candidate], candidate: Candidate) -> None:
    held = best.get(candidate.document_id)
    if held is None or candidate.score > held.score:
        best[candidate.document_id] = candidate


def _rank(candidate: Candidate) -> tuple[float, str]:
    return (-candidate.score, candidate.name)


def _regroup(flat: Sequence[T], sizes: Sequence[int]) -> list[list[T]]:
    """Split ``flat`` into consecutive groups of the given ``sizes``."""
    groups: list[list[T]] = []
    start = 0
    for size in sizes:
        groups.append(list(flat[start : start + size]))
        start += size
    return groups


def _unit(vector: Sequence[float]) -> array[float]:
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return array("d", (value / norm for value in vector))


def _dot(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))
