"""Calibration probe for the document-resolution pair score (chapter D7b).

Reads ``gold_pairs_v1.tsv`` only. Each gold pair is scored with the D2 ``score_pair`` as a best-member pair: the German
cosine is the member signal and every other signal is absent. The probe makes no network call, reads no credential
and prints no environment value.

Run from the worktree root with an empty process environment, so that no shell variable is read:

    env -i PATH="$PATH" PYTHONPATH=apps/api apps/api/.venv/bin/python .plans/document-resolution/probes/calibration_probe.py
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import pathlib
from collections.abc import Sequence
from typing import Final

from app.config import Settings
from app.features.resolution.domain.evidence import PairEvidence, score_pair
from app.features.resolution.domain.settings import ResolutionSettings

HERE: Final = pathlib.Path(__file__).resolve().parent
GOLD: Final = HERE / "gold_pairs_v1.tsv"
RUN_DATE: Final = dt.datetime.now(dt.UTC).date().isoformat()


@dataclasses.dataclass(frozen=True, slots=True)
class GoldPair:
    """One labelled slug pair: its German cosine and whether both titles name the same document."""

    cosine: float
    same_document: bool


def _parse_flag(value: str) -> bool:
    """Return the same-document flag of one gold row, and reject any value other than ``yes`` or ``no``."""
    if value == "yes":
        return True
    if value == "no":
        return False
    raise ValueError(f"same_document must be yes or no, found {value!r}")


def read_gold(path: pathlib.Path = GOLD) -> list[GoldPair]:
    """Return every gold pair in the committed TSV file."""
    with path.open(encoding="utf-8") as handle:
        return [
            GoldPair(cosine=float(row["cosine"]), same_document=_parse_flag(row["same_document"]))
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def placeholder_weights() -> ResolutionSettings:
    """Return the signal weights at their declared defaults, without reading the environment."""
    return ResolutionSettings.from_settings(Settings.model_construct())


def raw_scores(pairs: Sequence[GoldPair], weights: ResolutionSettings) -> list[float]:
    """Return the raw pair score of each gold pair, using the best-member cosine as the only signal."""
    return [
        score_pair(PairEvidence(exact_alias=False, cannot_link=False, member_cosine=pair.cosine), weights)
        for pair in pairs
    ]


def main() -> int:
    """Read the gold pairs, score them, and print the pair count and the score range."""
    pairs = read_gold()
    scores = raw_scores(pairs, placeholder_weights())
    same = sum(pair.same_document for pair in pairs)
    print(f"gold file: {GOLD.name}  run date: {RUN_DATE}")
    print(f"pairs: {len(pairs)}  same document: {same}")
    print(f"raw score range: {min(scores):.6f} to {max(scores):.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
