"""``items sample-key``: the draw, the key rows and the key file that is never overwritten (D2, step 8)."""

from __future__ import annotations

import random
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

import pytest
from discovery_ingest.items.models import EntriesPage, EntryRead
from discovery_ingest.linking.key_file import KeyFileError, KeyFileExistsError, KeyRow, read_key, write_key
from discovery_ingest.linking.key_sample import (
    KeySampleError,
    SampleSpec,
    WeightedEntry,
    collect_entries,
    draw_texts,
    sample_key,
)
from discovery_ingest.linking.retrieval import Candidate

DOCUMENT = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
ENTRIES = [WeightedEntry(f"entry {number}", weight) for number, weight in enumerate([5, 1, 3, 1, 8, 2])]
SHA_A = "a" * 64
SHA_B = "b" * 64


def _probe_draw(entries: Sequence[WeightedEntry], size: int, seed: int) -> list[str]:
    """Return the draw of ``probes/linking/retrieve.py``: weighted picks, each text kept once."""
    rng = random.Random(seed)
    texts = [entry.text for entry in entries]
    weights = [entry.service_count for entry in entries]
    sample: list[str] = []
    while len(sample) < size:
        pick = rng.choices(texts, weights)[0]
        if pick not in sample:
            sample.append(pick)
    return sample


class FakeCandidates:
    """Offer one candidate named after each entry, and record the entries it was asked about."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def candidates_for(self, entries: Sequence[str]) -> list[list[Candidate]]:
        """Return one candidate per entry and record the call."""
        self.calls.append(list(entries))
        return [[Candidate(DOCUMENT, f"name of {entry}", 0.9)] for entry in entries]


class FakeEntries:
    """Serve the entries page by page, keyed by the cursor that asks for each page."""

    def __init__(self, pages: dict[str | None, EntriesPage]) -> None:
        self._pages = pages

    def entries_page(self, *, cursor: str | None, limit: int) -> EntriesPage:
        """Return the page that ``cursor`` asks for."""
        assert limit > 0
        return self._pages[cursor]


def _entry(text_sha256: str, text: str, service_count: int) -> EntryRead:
    """Return one entry as the API serves it, without a decision."""
    return EntryRead(text_sha256=text_sha256, text=text, service_count=service_count, decision=None)


def test_draw_is_the_probe_draw_with_distinct_texts() -> None:
    """Happy path: the draw is the probe's weighted draw for seed 7, and it holds each text once."""
    drawn = draw_texts(ENTRIES, size=4, seed=7)

    assert drawn == _probe_draw(ENTRIES, 4, 7)
    assert len(set(drawn)) == 4


def test_draw_refuses_a_size_the_entries_cannot_fill() -> None:
    """Negative path: a size of zero, or more texts than exist, raises before any draw."""
    with pytest.raises(KeySampleError, match="6 distinct"):
        draw_texts(ENTRIES, size=7, seed=7)
    with pytest.raises(KeySampleError):
        draw_texts(ENTRIES, size=0, seed=7)


def test_collect_entries_reads_every_page_in_text_hash_order() -> None:
    """Happy path: every page is read until there is no next cursor, and the entries are sorted by text hash."""
    first = EntriesPage(entries=[_entry(SHA_B, "zweite", 3)], next_cursor=SHA_B)
    second = EntriesPage(entries=[_entry(SHA_A, "erste", 2)], next_cursor=None)

    collected = collect_entries(FakeEntries({None: first, SHA_B: second}))

    assert collected == [WeightedEntry("erste", 2), WeightedEntry("zweite", 3)]


def test_sample_key_writes_weighted_unlabelled_rows(tmp_path: Path) -> None:
    """Happy path: each row holds one drawn text, its offered names, and no label yet."""
    out = tmp_path / "key.jsonl"
    candidates = FakeCandidates()

    written = sample_key(SampleSpec(out=out, size=4, seed=7), ENTRIES, candidates)
    rows = read_key(out)

    assert written == len(rows) == 4
    assert [row.entry for row in rows] == draw_texts(ENTRIES, size=4, seed=7)
    assert [row.n for row in rows] == [0, 1, 2, 3]
    assert all(row.required is None and row.acceptable == [] and not row.checked_by_owner for row in rows)
    assert all(row.offered == [f"name of {row.entry}"] for row in rows)
    assert candidates.calls == [[row.entry for row in rows]]


def test_sample_key_never_overwrites_a_file(tmp_path: Path) -> None:
    """Negative path: an existing key file stays as it is, and no candidate is asked for it."""
    out = tmp_path / "key.jsonl"
    out.write_text("labelled by hand\n", encoding="utf-8")
    candidates = FakeCandidates()

    with pytest.raises(KeyFileExistsError):
        sample_key(SampleSpec(out=out, size=4, seed=7), ENTRIES, candidates)

    assert out.read_text(encoding="utf-8") == "labelled by hand\n"
    assert candidates.calls == []


def test_sample_key_refuses_a_size_before_any_call(tmp_path: Path) -> None:
    """Negative path: a size larger than the entries raises before the candidates are asked and writes no file."""
    out = tmp_path / "key.jsonl"
    candidates = FakeCandidates()

    with pytest.raises(KeySampleError):
        sample_key(SampleSpec(out=out, size=7, seed=7), ENTRIES, candidates)

    assert not out.exists()
    assert candidates.calls == []


def test_key_rows_round_trip_as_json_lines(tmp_path: Path) -> None:
    """Happy path: rows written with ``write_key`` come back equal from ``read_key``, in order."""
    rows = [
        KeyRow(n=0, entry="Personalausweis oder Reisepass", offered=["Personalausweis"], required=["Personalausweis"]),
        KeyRow(
            n=1, entry="Führerschein", offered=["Fahrerlaubnis"], required=None, acceptable=[], checked_by_owner=True
        ),
    ]
    path = tmp_path / "key.jsonl"

    write_key(path, rows)

    assert read_key(path) == rows
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_read_key_rejects_a_broken_line_with_its_number(tmp_path: Path) -> None:
    """Negative path: a row without an entry text raises, and the message names its line."""
    path = tmp_path / "key.jsonl"
    good = KeyRow(n=0, entry="Meldebescheinigung", offered=[]).model_dump_json()
    path.write_text(f'{good}\n{{"n": 1, "entry": ""}}\n', encoding="utf-8")

    with pytest.raises(KeyFileError, match="line 2"):
        read_key(path)
