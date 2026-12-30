"""Draw the entries of the key: the mention-weighted draw of the probe, and one unlabelled row per drawn text (D2, step 8)."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from operator import attrgetter
from pathlib import Path

from discovery_ingest.items.models import EntryRead
from discovery_ingest.linking.key_file import KeyRow, refuse_existing, write_key
from discovery_ingest.linking.ports import CandidateSource, EntriesSource
from discovery_ingest.linking.retrieval import Candidate

ENTRY_PAGE = 1000
"""The entries asked for per page; the largest page the API serves."""


class KeySampleError(ValueError):
    """A sample that the entries cannot fill."""


@dataclass(frozen=True, slots=True)
class WeightedEntry:
    """One distinct entry text with its service count, which weighs it in the draw."""

    text: str
    service_count: int


@dataclass(frozen=True, slots=True)
class SampleSpec:
    """What one sample writes: the key file, the number of rows and the seed of the draw."""

    out: Path
    size: int
    seed: int


@dataclass(frozen=True, slots=True)
class SamplePorts:
    """The entries that the draw picks from, and the source of the names each row offers."""

    entries: Sequence[WeightedEntry]
    candidates: CandidateSource


def collect_entries(source: EntriesSource) -> list[WeightedEntry]:
    """Return every entry text of ``source``, sorted by the hash of the text so that one seed draws the same rows."""
    found = sorted(_all_entries(source), key=attrgetter("text_sha256"))
    return [WeightedEntry(entry.text, entry.service_count) for entry in found]


def draw_texts(entries: Sequence[WeightedEntry], *, size: int, seed: int) -> list[str]:
    """Return ``size`` distinct texts, each pick weighted by its service count, as ``probes/linking/retrieve.py`` draws them."""
    if not 1 <= size <= len(entries):
        raise KeySampleError(f"size {size} needs between 1 and {len(entries)} distinct entries")
    rng = random.Random(seed)
    texts = [entry.text for entry in entries]
    weights = [entry.service_count for entry in entries]
    picked: dict[str, None] = {}
    while len(picked) < size:
        picked.setdefault(rng.choices(texts, weights)[0], None)
    return list(picked)


def sample_key(spec: SampleSpec, entries: Sequence[WeightedEntry], candidates: CandidateSource) -> int:
    """Write the key file of ``spec`` with one unlabelled row per drawn text, and return the number of rows."""
    refuse_existing(spec.out)
    texts = draw_texts(entries, size=spec.size, seed=spec.seed)
    rows = _key_rows(texts, candidates.candidates_for(texts))
    write_key(spec.out, rows)
    return len(rows)


def _all_entries(source: EntriesSource) -> list[EntryRead]:
    """Return the entries of every page, following the cursor until the last page."""
    found: list[EntryRead] = []
    cursor: str | None = None
    while True:
        page = source.entries_page(cursor=cursor, limit=ENTRY_PAGE)
        found.extend(page.entries)
        if page.next_cursor is None:
            return found
        cursor = page.next_cursor


def _key_rows(texts: Sequence[str], offered: Sequence[Sequence[Candidate]]) -> list[KeyRow]:
    """Return one unlabelled row per text, offering the names of its candidates."""
    return [
        KeyRow(n=number, entry=text, offered=[candidate.name for candidate in names])
        for number, (text, names) in enumerate(zip(texts, offered, strict=True))
    ]
