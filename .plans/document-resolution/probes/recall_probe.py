"""Read-only recall and separation probe for the D0 gold set.

Reads ``gold_labels_v1.tsv``, loads the current German vectors for those
candidates, and measures on the production pool:

* recall at k=10 and k=30 for ordered same-document pairs, and
* cosine separation of same-document and different-document slug pairs.

It writes one JSON file with every metric, the SQL that produced it and the
run date. It prints no connection string and no credential value.
"""

from __future__ import annotations

import collections
import csv
import datetime as dt
import json
import os
import pathlib
import statistics
import sys
from typing import Any

import psycopg

HERE = pathlib.Path(__file__).resolve().parent
RUN_DATE = dt.datetime.now(dt.UTC).date().isoformat()
LABELS = HERE / "gold_sample_v1.tsv"
OUT = HERE / "out" / f"recall-{RUN_DATE}.json"
MODEL = "@cf/qwen/qwen3-embedding-0.6b"
NON_SLUG = {"multi", "none", "unclear"}

NEIGHBOURS_SQL = (
    "select a.candidate_id, b.candidate_id, b.cos from candidate_embedding a "
    "cross join lateral (select x.candidate_id, 1 - (x.embedding <=> a.embedding) as cos "
    "from candidate_embedding x where x.model = a.model and x.locale = a.locale "
    "and x.candidate_id <> a.candidate_id order by x.embedding <=> a.embedding limit 30) b "
    "where a.model = %(model)s and a.locale = 'de' and a.candidate_id = any(%(ids)s)"
)
PAIR_SQL = (
    "select a.candidate_id, b.candidate_id, 1 - (a.embedding <=> b.embedding) "
    "from candidate_embedding a join candidate_embedding b "
    "on b.model = a.model and b.locale = a.locale and b.candidate_id <> a.candidate_id "
    "where a.model = %(model)s and a.locale = 'de' and a.candidate_id = any(%(ids)s) "
    "and b.candidate_id = any(%(ids)s)"
)


def _dsn() -> str:
    """Return the libpq form of ``DATABASE_URL``, read from the environment only."""
    return os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)


def _load_gold() -> list[dict[str, str]]:
    """Read the committed gold label file."""
    with LABELS.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _ranked(rows: list[tuple[Any, ...]]) -> dict[str, list[tuple[str, float]]]:
    """Group neighbour rows by source id, best cosine first."""
    out: dict[str, list[tuple[str, float]]] = collections.defaultdict(list)
    for src, dst, cos in rows:
        out[str(src)].append((str(dst), float(cos)))
    for values in out.values():
        values.sort(key=lambda item: -item[1])
    return out


def _recall(ranked: dict[str, list[tuple[str, float]]], pairs: list[tuple[str, str]], k: int) -> float | None:
    """Return the share of ordered pairs whose partner is in the top ``k``."""
    if not pairs:
        return None
    hits = sum(1 for a, b in pairs if b in {dst for dst, _ in ranked.get(a, [])[:k]})
    return round(hits / len(pairs), 4)


def _band(value: float) -> str:
    """Return the 0.05-wide cosine band label containing ``value``."""
    low = min(int(value / 0.05) * 0.05, 0.95)
    return f"{low:.2f}-{low + 0.05:.2f}"


def _separation(cos_by_pair: dict[tuple[str, str], float], same: dict[str, str]) -> dict[str, Any]:
    """Count same and different slug pairs per cosine band and summarise each side."""
    bands: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    same_cos, diff_cos = [], []
    for (a, b), cos in cos_by_pair.items():
        if a >= b:
            continue
        kind = "same" if same[a] == same[b] else "different"
        bands[_band(cos)][kind] += 1
        (same_cos if kind == "same" else diff_cos).append(cos)
    return {
        "same_pairs": len(same_cos),
        "different_pairs": len(diff_cos),
        "same_cos_median": round(statistics.median(same_cos), 4) if same_cos else None,
        "different_cos_median": round(statistics.median(diff_cos), 4) if diff_cos else None,
        "bands": {k: dict(v) for k, v in sorted(bands.items())},
    }


def measure(cur: psycopg.Cursor[Any], gold: list[dict[str, str]]) -> dict[str, Any]:
    """Run the neighbour and pair queries and return the metric block."""
    ids = [row["candidate_id"] for row in gold]
    label = {row["candidate_id"]: row["label"] for row in gold}
    cur.execute(NEIGHBOURS_SQL, {"model": MODEL, "ids": ids})
    ranked = _ranked(cur.fetchall())
    cur.execute(PAIR_SQL, {"model": MODEL, "ids": ids})
    cos_by_pair = {(str(a), str(b)): float(c) for a, b, c in cur.fetchall()}
    slug_ids = [i for i in ids if label[i] not in NON_SLUG]
    same_pairs = [
        (a, b) for a in slug_ids for b in slug_ids
        if a != b and label[a] == label[b]
    ]
    same = {i: label[i] for i in slug_ids}
    slug_cos = {k: v for k, v in cos_by_pair.items() if k[0] in same and k[1] in same}
    hard_neg = [
        cos for a in slug_ids for dst, cos in ranked.get(a, [])[:10]
        if dst in same and same[dst] != same[a]
    ]
    return {
        "gold_rows": len(gold),
        "slug_labelled_rows": len(slug_ids),
        "same_document_ordered_pairs": len(same_pairs),
        "recall_at_10": _recall(ranked, same_pairs, 10),
        "recall_at_30": _recall(ranked, same_pairs, 30),
        "separation_all_slug_pairs": _separation(slug_cos, same),
        "hard_negatives_in_top10": {
            "count": len(hard_neg),
            "cos_median": round(statistics.median(hard_neg), 4) if hard_neg else None,
        },
    }


def main() -> int:
    """Connect read-only, measure, write the JSON and print a summary line."""
    gold = _load_gold()
    try:
        conn = psycopg.connect(
            _dsn(),
            connect_timeout=10,
            options="-c default_transaction_read_only=on -c statement_timeout=120000",
        )
    except psycopg.OperationalError as exc:
        print(f"unreached: {type(exc).__name__}")
        return 2
    with conn, conn.cursor() as cur:
        metrics = measure(cur, gold)
    payload = {
        "run_date": RUN_DATE,
        "gold_file": LABELS.name,
        "queries": {
            "neighbours_top30_de": NEIGHBOURS_SQL,
            "pairs_within_gold_de": PAIR_SQL,
        },
        "metrics": metrics,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
