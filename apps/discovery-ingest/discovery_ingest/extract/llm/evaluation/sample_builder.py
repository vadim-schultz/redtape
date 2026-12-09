"""Draw a stratified sample of captured pages for labelling; the same seed draws the same sample."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from discovery_ingest.extract.llm.schema import Code, PageKind

NO_CODE: Final = "none"
"""The code of a stratum whose pages carry no category."""
StratumKey = tuple[PageKind, Code]


@dataclass(frozen=True, slots=True)
class SamplePage:
    """A page offered for labelling: its kind, its codes and its capture, which is ``None`` when it was never captured."""

    page_id: str
    page_kind: PageKind
    category_codes: tuple[Code, ...]
    capture_id: str | None


def stratum_key(page: SamplePage) -> StratumKey:
    """Return the page kind with the smallest of its category codes, or :data:`NO_CODE` when it has none."""
    return page.page_kind, min(page.category_codes, default=NO_CODE)


def _group_by_stratum(pages: Sequence[SamplePage]) -> dict[StratumKey, list[SamplePage]]:
    groups: dict[StratumKey, list[SamplePage]] = defaultdict(list)
    for page in pages:
        groups[stratum_key(page)].append(page)
    return groups


def _draw_stratum(members: Sequence[SamplePage], *, per_stratum: int, rng: random.Random) -> list[SamplePage]:
    ordered = sorted(members, key=lambda page: page.page_id)
    return rng.sample(ordered, min(per_stratum, len(ordered)))


def draw_sample(pages: Sequence[SamplePage], *, per_stratum: int, seed: int) -> list[SamplePage]:
    """Return up to ``per_stratum`` captured pages from each stratum, strata in key order, drawn with ``seed``."""
    groups = _group_by_stratum([page for page in pages if page.capture_id is not None])
    rng = random.Random(seed)
    sample: list[SamplePage] = []
    for key in sorted(groups):
        sample.extend(_draw_stratum(groups[key], per_stratum=per_stratum, rng=rng))
    return sample
