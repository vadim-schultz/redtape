"""Calibration probe for the document-resolution pair score (chapter D7b).

Reads ``gold_pairs_v1.tsv`` only. Each gold pair is scored with the D2 ``score_pair`` as a best-member pair: the German
cosine is the member signal and every other signal is absent. The probe makes no network call, reads no credential
and prints no environment value.

It writes ``calibration_v1.json`` beside ``seed_v1.json`` and prints the measured tables. The file holds three views of
the same gold pairs:

* ``bins``: the pairs and the same-document share in each raw-score bin of width 0.05.
* ``points``: a monotone table for the D2 ``Calibration`` parser. It is the isotonic fit (pool adjacent violators,
  weighted by pair count) of the bin shares, so the precision never falls as the score rises.
* ``at_or_above`` and ``accept``: the accept rule. The accept is the lowest distinct raw score whose precision over all
  gold pairs at or above it is at least 0.97, or 1.0 when no score reaches it.

Run from the worktree root with an empty process environment, so that no shell variable is read:

    env -i PATH="$PATH" PYTHONPATH=apps/api apps/api/.venv/bin/python .plans/document-resolution/probes/calibration_probe.py
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import json
import math
import pathlib
from collections.abc import Mapping, Sequence
from typing import Final, TypeAlias

from app.config import Settings
from app.features.resolution.domain.evidence import PairEvidence, score_pair
from app.features.resolution.domain.settings import ResolutionSettings

JsonValue: TypeAlias = "str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]"

HERE: Final = pathlib.Path(__file__).resolve().parent
ROOT: Final = HERE.parents[2]
GOLD: Final = HERE / "gold_pairs_v1.tsv"
OUTPUT: Final = ROOT / "apps" / "api" / "app" / "features" / "resolution" / "data" / "calibration_v1.json"
RUN_DATE: Final = dt.datetime.now(dt.UTC).date().isoformat()
BIN_WIDTH: Final = 0.05
BIN_COUNT: Final = 20
TARGET_PRECISION: Final = 0.97
NO_SCORE_ACCEPT: Final = 1.0


@dataclasses.dataclass(frozen=True, slots=True)
class GoldPair:
    """One labelled slug pair: its German cosine and whether both titles name the same document."""

    cosine: float
    same_document: bool


@dataclasses.dataclass(frozen=True, slots=True)
class Tally:
    """A count of gold pairs and the number of them that name the same document."""

    pairs: int
    same_document: int

    def precision(self) -> float | None:
        """Return the same-document share, or None when the tally holds no pair."""
        return self.same_document / self.pairs if self.pairs else None


@dataclasses.dataclass(frozen=True, slots=True)
class AcceptScan:
    """The accept rule's outcome: how many distinct scores were scanned, how many qualified, and the lowest one."""

    distinct_scores: int
    qualifying_scores: int
    lowest_score: float | None
    lowest_tally: Tally | None


@dataclasses.dataclass(slots=True)
class _Block:
    """A run of adjacent bins pooled by the isotonic fit."""

    same_document: int
    pairs: int
    bins: int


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


def _bin_index(score: float) -> int:
    """Return the index of the raw-score bin that holds ``score``. The last bin is closed at 1.0."""
    return min(BIN_COUNT - 1, math.floor(score / BIN_WIDTH + 1e-9))


def bin_tallies(pairs: Sequence[GoldPair], scores: Sequence[float]) -> list[Tally]:
    """Return the tally of every raw-score bin, in ascending order of score."""
    tallies = [Tally(pairs=0, same_document=0) for _ in range(BIN_COUNT)]
    for pair, score in zip(pairs, scores, strict=True):
        index = _bin_index(score)
        current = tallies[index]
        tallies[index] = Tally(pairs=current.pairs + 1, same_document=current.same_document + pair.same_document)
    return tallies


def _pool(blocks: list[_Block], block: _Block) -> None:
    """Append ``block`` and merge it backwards while the precision of the block before it is higher."""
    blocks.append(block)
    while len(blocks) > 1 and _higher_than(blocks[-2], blocks[-1]):
        last = blocks.pop()
        previous = blocks.pop()
        blocks.append(
            _Block(
                same_document=previous.same_document + last.same_document,
                pairs=previous.pairs + last.pairs,
                bins=previous.bins + last.bins,
            )
        )


def _higher_than(left: _Block, right: _Block) -> bool:
    """Return True when the precision of ``left`` exceeds that of ``right``, compared without division."""
    return left.same_document * right.pairs > right.same_document * left.pairs


def isotonic_precisions(tallies: Sequence[Tally]) -> dict[int, float]:
    """Return the non-decreasing precision of each non-empty bin, from the pool-adjacent-violators fit."""
    blocks: list[_Block] = []
    indexed = [(index, tally) for index, tally in enumerate(tallies) if tally.pairs]
    for _, tally in indexed:
        _pool(blocks, _Block(same_document=tally.same_document, pairs=tally.pairs, bins=1))
    fitted: dict[int, float] = {}
    position = 0
    for block in blocks:
        for index, _ in indexed[position : position + block.bins]:
            fitted[index] = block.same_document / block.pairs
        position += block.bins
    return fitted


def accept_scan(pairs: Sequence[GoldPair], scores: Sequence[float]) -> AcceptScan:
    """Apply the accept rule over every distinct raw score and return the lowest score that reaches the target."""
    ordered = sorted(zip(scores, pairs, strict=True), key=lambda item: item[0], reverse=True)
    distinct = len({score for score, _ in ordered})
    qualifying = _qualifying_steps(ordered)
    if not qualifying:
        return AcceptScan(distinct_scores=distinct, qualifying_scores=0, lowest_score=None, lowest_tally=None)
    lowest_score, lowest_tally = qualifying[-1]
    return AcceptScan(
        distinct_scores=distinct,
        qualifying_scores=len(qualifying),
        lowest_score=lowest_score,
        lowest_tally=lowest_tally,
    )


def _qualifying_steps(ordered: Sequence[tuple[float, GoldPair]]) -> list[tuple[float, Tally]]:
    """Return each distinct score, from the highest down, whose at-or-above precision reaches the target."""
    steps: list[tuple[float, Tally]] = []
    seen = Tally(pairs=0, same_document=0)
    for score, group in _groups(ordered):
        seen = Tally(pairs=seen.pairs + len(group), same_document=seen.same_document + sum(group))
        if seen.same_document / seen.pairs >= TARGET_PRECISION:
            steps.append((score, seen))
    return steps


def _groups(ordered: Sequence[tuple[float, GoldPair]]) -> list[tuple[float, list[bool]]]:
    """Group the descending (score, pair) sequence by score, keeping each group's same-document flags."""
    groups: list[tuple[float, list[bool]]] = []
    for score, pair in ordered:
        if groups and groups[-1][0] == score:
            groups[-1][1].append(pair.same_document)
        else:
            groups.append((score, [pair.same_document]))
    return groups


def at_or_above(pairs: Sequence[GoldPair], scores: Sequence[float], edge: float) -> Tally:
    """Return the tally of the gold pairs whose raw score is at or above ``edge``."""
    selected = [pair.same_document for pair, score in zip(pairs, scores, strict=True) if score >= edge]
    return Tally(pairs=len(selected), same_document=sum(selected))


def _rounded(value: float) -> float:
    """Return ``value`` rounded to six decimals, which keeps the order of a monotone table."""
    return round(value, 6)


def _share(tally: Tally) -> JsonValue:
    """Return the precision of a tally as a rounded JSON number, or null when it holds no pair."""
    precision = tally.precision()
    return None if precision is None else _rounded(precision)


def _tally_fields(tally: Tally) -> dict[str, JsonValue]:
    """Return the pair count, the same-document count and the precision of a tally, as JSON fields."""
    return {"pairs": tally.pairs, "same_document": tally.same_document, "precision": _share(tally)}


def _bin_rows(tallies: Sequence[Tally]) -> list[JsonValue]:
    """Return one JSON row for each bin, with its bounds, counts and measured precision."""
    return [
        {"lower": _rounded(index * BIN_WIDTH), "upper": _rounded((index + 1) * BIN_WIDTH), **_tally_fields(tally)}
        for index, tally in enumerate(tallies)
    ]


def _point_rows(tallies: Sequence[Tally]) -> list[JsonValue]:
    """Return the monotone table: one point at the centre of each non-empty bin."""
    fitted = isotonic_precisions(tallies)
    return [
        {"score": _rounded((index + 0.5) * BIN_WIDTH), "precision": _rounded(fitted[index])} for index in sorted(fitted)
    ]


def _edge_rows(pairs: Sequence[GoldPair], scores: Sequence[float]) -> list[JsonValue]:
    """Return the at-or-above rows at each bin lower edge from 0.00 to 0.95."""
    edges = [_rounded(index * BIN_WIDTH) for index in range(BIN_COUNT)]
    return [{"score": edge, **_tally_fields(at_or_above(pairs, scores, edge))} for edge in edges]


def _accept_fields(scan: AcceptScan) -> dict[str, JsonValue]:
    """Return the accept value, its case and its support, following the accept rule."""
    if scan.lowest_score is None or scan.lowest_tally is None:
        return {"accept": NO_SCORE_ACCEPT, "accept_case": "not_reached", "accept_support": None}
    support: dict[str, JsonValue] = {
        "score": scan.lowest_score,
        "pairs": scan.lowest_tally.pairs,
        "same_document": scan.lowest_tally.same_document,
        "precision": _share(scan.lowest_tally),
    }
    return {"accept": scan.lowest_score, "accept_case": "reached", "accept_support": support}


def _header(total: Tally) -> dict[str, JsonValue]:
    """Return the provenance fields: the version, the run date, the gold file, the label status and the counts."""
    return {
        "version": "calibration_v1",
        "built_on": RUN_DATE,
        "gold_file": ".plans/document-resolution/probes/gold_pairs_v1.tsv",
        "label_status": "unverified",
        "pairs": total.pairs,
        "same_document": total.same_document,
        "raw_score": "best-member cosine, clamped to [0, 1] by the D2 score_pair; no other signal",
        "bin_width": BIN_WIDTH,
    }


def build_payload(pairs: Sequence[GoldPair], scores: Sequence[float]) -> dict[str, JsonValue]:
    """Return the calibration document for the gold pairs and their raw scores."""
    tallies = bin_tallies(pairs, scores)
    scan = accept_scan(pairs, scores)
    total = Tally(pairs=len(pairs), same_document=sum(pair.same_document for pair in pairs))
    return {
        **_header(total),
        "bins": _bin_rows(tallies),
        "points": _point_rows(tallies),
        "at_or_above": _edge_rows(pairs, scores),
        "accept_rule": (
            "lowest distinct raw score whose precision over all gold pairs at or above it is at least 0.97; "
            "1.0 when no score reaches it"
        ),
        "accept_scan": {"distinct_scores": scan.distinct_scores, "qualifying_scores": scan.qualifying_scores},
        **_accept_fields(scan),
    }


def _print_tables(tallies: Sequence[Tally], payload: Mapping[str, JsonValue]) -> None:
    """Print the bin table and the accept result, with the gold file and the run date."""
    print(f"gold file: {GOLD.name}  run date: {RUN_DATE}  label status: {payload['label_status']}")
    print(f"pairs: {payload['pairs']}  same document: {payload['same_document']}")
    print("score bin          pairs  same  precision")
    for index, tally in enumerate(tallies):
        precision = tally.precision()
        share = "null" if precision is None else f"{_rounded(precision):.6f}"
        label = f"[{index * BIN_WIDTH:.2f}, {(index + 1) * BIN_WIDTH:.2f})"
        print(f"{label:<18} {tally.pairs:>5}  {tally.same_document:>4}  {share}")
    print(f"accept: {payload['accept']}  case: {payload['accept_case']}  support: {payload['accept_support']}")


def main() -> int:
    """Score the gold pairs, write calibration_v1.json and print the measured tables."""
    pairs = read_gold()
    scores = raw_scores(pairs, placeholder_weights())
    payload = build_payload(pairs, scores)
    OUTPUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _print_tables(bin_tallies(pairs, scores), payload)
    print(f"wrote: {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
