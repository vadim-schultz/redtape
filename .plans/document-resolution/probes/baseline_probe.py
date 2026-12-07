"""Read-only baseline probe for document resolution (chapter D0).

Reads the production candidate pool through ``DATABASE_URL`` in a read-only
session and writes one JSON file with every metric, the query that produced it
and the run date. It prints no connection string and no credential value.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import os
import pathlib
import statistics
import sys
from typing import Any

import psycopg

RUN_DATE = dt.datetime.now(dt.UTC).date().isoformat()
OUT = pathlib.Path(__file__).resolve().parent / "out" / f"baseline-{RUN_DATE}.json"
SOFT_LIMIT_BYTES = 475_000_000  # app/config.py: db_soft_limit_bytes default
NEURON_CAP_DEFAULT = 9500  # app/config.py: budget_neurons_daily default
MODEL = "@cf/qwen/qwen3-embedding-0.6b"  # app/config.py: embedding_model default

SQL: dict[str, str] = {
    "candidate_count": "select count(*) from discovery_document_candidate",
    "candidate_by_status": (
        "select status::text, count(*) from discovery_document_candidate group by 1 order by 1"
    ),
    "jurisdiction_count": (
        "select count(distinct jurisdiction_id) from discovery_document_candidate"
    ),
    "mention_category_coverage": (
        "select count(distinct m.candidate_id) from discovery_candidate_mention m "
        "where cardinality(m.category_codes) > 0"
    ),
    "title_locale_keys": (
        "select k, count(*) from discovery_document_candidate c, "
        "jsonb_object_keys(c.title_i18n) k group by k order by 2 desc"
    ),
    "titles_de": (
        "select id, jurisdiction_id, title_i18n->>'de' from discovery_document_candidate"
    ),
    "mention_per_candidate": (
        "select m.candidate_id, count(*) from discovery_candidate_mention m group by 1"
    ),
    "edge_degree": (
        "select c.id, "
        "(select count(*) from discovery_candidate_edge e where e.parent_candidate_id = c.id) "
        "+ (select count(*) from discovery_candidate_edge e where e.required_candidate_id = c.id) "
        "from discovery_document_candidate c"
    ),
    "embedding_coverage": (
        "select model, locale, count(*), count(distinct candidate_id) "
        "from candidate_embedding group by 1, 2 order by 1, 2"
    ),
    "db_size_bytes": "select pg_database_size(current_database())",
    "budget_ledger": (
        "select period, resource, used, exhausted from discovery_budget_ledger "
        "order by period desc, resource limit 40"
    ),
    "knn10_de": (
        "select a.candidate_id, b.candidate_id, 1 - (a.embedding <=> b.embedding) "
        "from candidate_embedding a cross join lateral ("
        "select candidate_id, embedding from candidate_embedding b "
        "where b.model = a.model and b.locale = a.locale "
        "and b.candidate_id <> a.candidate_id "
        "order by b.embedding <=> a.embedding limit 10) b "
        "where a.model = %(model)s and a.locale = 'de'"
    ),
}


def _dsn() -> str:
    """Return the libpq form of ``DATABASE_URL``, read from the environment only."""
    return os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)


def _run(cur: psycopg.Cursor[Any], name: str) -> list[tuple[Any, ...]]:
    """Execute the named query and return all rows."""
    params = {"model": MODEL} if name == "knn10_de" else None
    cur.execute(SQL[name], params)
    return cur.fetchall()


def _title_stats(rows: list[tuple[Any, ...]]) -> dict[str, Any]:
    """Summarise normalised German titles: distinct count and top-N coverage."""
    counts: collections.Counter[str] = collections.Counter()
    for _, _, title in rows:
        if title:
            counts[" ".join(title.lower().split())] += 1
    total = sum(counts.values())
    ranked = [n for _, n in counts.most_common()]
    coverage = {
        f"top_{n}": round(sum(ranked[:n]) / total, 4) if total else None
        for n in (10, 50, 100, 500)
    }
    return {
        "titles_with_de": total,
        "distinct_normalised_titles": len(counts),
        "coverage": coverage,
    }


FRAGMENT_VERBS = ("ist", "sind", "wird", "werden", "Sie", "Ihr", "Ihre", "ihre")


def _fragment_stats(rows: list[tuple[Any, ...]]) -> dict[str, Any]:
    """Count titles that look like sentence fragments rather than document names.

    The heuristic is deliberately simple and unverified: a lowercase first
    letter, a length above 80 characters, or a finite verb or pronoun.
    """
    titles = [str(title) for _, _, title in rows if title]
    lower = sum(1 for t in titles if t[:1].islower())
    long = sum(1 for t in titles if len(t) > 80)
    verb = sum(
        1 for t in titles
        if any(f" {w} " in f" {t} " or t.startswith(f"{w} ") for w in FRAGMENT_VERBS)
    )
    union = sum(
        1 for t in titles
        if t[:1].islower() or len(t) > 80
        or any(f" {w} " in f" {t} " for w in FRAGMENT_VERBS)
    )
    total = len(titles)
    return {
        "heuristic": "lowercase first letter, or length over 80, or a finite verb or pronoun",
        "titles": total,
        "lowercase_initial": lower,
        "longer_than_80": long,
        "verb_or_pronoun": verb,
        "union": union,
        "union_share": round(union / total, 4) if total else None,
    }


def _distribution(values: list[int]) -> dict[str, Any]:
    """Return count, min, median, p90, max and mean of ``values``."""
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))]
    return {
        "n": len(ordered),
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p90": p90,
        "max": ordered[-1],
        "mean": round(statistics.fmean(ordered), 3),
    }


def _band_histogram(cosines: list[float]) -> dict[str, int]:
    """Count neighbour pairs in cosine bands of width 0.05."""
    bands: collections.Counter[str] = collections.Counter()
    for value in cosines:
        low = min(int(value / 0.05) * 0.05, 0.95)
        bands[f"{low:.2f}-{low + 0.05:.2f}"] += 1
    return dict(sorted(bands.items()))


def measure(cur: psycopg.Cursor[Any]) -> dict[str, Any]:
    """Run every query and return the metric block."""
    cand_rows = _run(cur, "titles_de")
    mentions = [n for _, n in _run(cur, "mention_per_candidate")]
    degree = [int(d) for _, d in _run(cur, "edge_degree")]
    knn = [float(c) for _, _, c in _run(cur, "knn10_de")]
    size = int(_run(cur, "db_size_bytes")[0][0])
    return {
        "candidate_count": int(_run(cur, "candidate_count")[0][0]),
        "candidate_by_status": _run(cur, "candidate_by_status"),
        "jurisdiction_count": int(_run(cur, "jurisdiction_count")[0][0]),
        "title_locale_keys": _run(cur, "title_locale_keys"),
        "titles": _title_stats(cand_rows),
        "fragment_like_titles": _fragment_stats(cand_rows),
        "candidates_with_category_codes": int(_run(cur, "mention_category_coverage")[0][0]),
        "mentions_per_candidate": _distribution(mentions),
        "edge_degree_per_candidate": _distribution(degree),
        "embedding_coverage": _run(cur, "embedding_coverage"),
        "db_size_bytes": size,
        "db_soft_limit_bytes": SOFT_LIMIT_BYTES,
        "db_headroom_bytes": SOFT_LIMIT_BYTES - size,
        "neuron_cap_config_default": NEURON_CAP_DEFAULT,
        "budget_ledger_recent": _run(cur, "budget_ledger"),
        "knn10_de_pairs": len(knn),
        "knn10_de_band_histogram": _band_histogram(knn),
    }


def main() -> int:
    """Connect read-only, measure, write the JSON file and print a summary."""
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
        metrics = measure(cur)
    result = {
        "run_date": RUN_DATE,
        "queries": SQL,
        "metrics": metrics,
    }
    OUT.write_text(json.dumps(result, default=str, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
