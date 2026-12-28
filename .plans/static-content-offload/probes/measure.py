"""Measure table, TOAST and index sizes of the production database, read-only.

The probe reads ``DATABASE_URL`` from the probe env file and nothing else from
it. It forces a read-only session, and it never prints a connection string or
any other secret value. Errors print the exception class and SQLSTATE only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final, TypedDict

import psycopg

PROBE_ENV_DEFAULT: Final[Path] = Path.home() / ".config" / "redtape" / "probe.env"
DATABASE_URL_KEY: Final[str] = "DATABASE_URL"
DB_SOFT_LIMIT_BYTES: Final[int] = 475_000_000
STATEMENT_TIMEOUT_MS: Final[int] = 60_000
INVENTORY_TABLES: Final[tuple[str, ...]] = (
    "catalogue_service",
    "discovery_claim",
    "resolution_decision",
    "candidate_search_text",
    "candidate_embedding",
    "discovery_candidate_mention",
    "discovery_candidate_edge",
    "document",
    "document_requirement",
)
EXIT_OK: Final[int] = 0
EXIT_NO_PROBE_ENV: Final[int] = 2
EXIT_PROBE_FAILED: Final[int] = 3
EXIT_MISSING_INVENTORY: Final[int] = 4

TABLE_SQL: Final[str] = """
SELECT c.relname,
       c.reltuples::bigint,
       pg_total_relation_size(c.oid),
       pg_relation_size(c.oid),
       pg_indexes_size(c.oid),
       CASE WHEN c.reltoastrelid = 0 THEN 0
            ELSE pg_total_relation_size(c.reltoastrelid) END
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY pg_total_relation_size(c.oid) DESC
"""

INDEX_SQL: Final[str] = """
SELECT t.relname, i.relname, am.amname, pg_relation_size(i.oid)
FROM pg_index x
JOIN pg_class i ON i.oid = x.indexrelid
JOIN pg_class t ON t.oid = x.indrelid
JOIN pg_am am ON am.oid = i.relam
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public' AND t.relname = ANY(%s)
ORDER BY pg_relation_size(i.oid) DESC
"""

DATABASE_SQL: Final[str] = """
SELECT current_setting('server_version'),
       pg_database_size(current_database()),
       pg_tablespace_size('pg_default')
"""


class TableSizes(TypedDict):
    """Size figures for one public table, in bytes."""

    table: str
    row_estimate: int
    total_bytes: int
    heap_bytes: int
    index_bytes: int
    toast_bytes: int


class IndexSize(TypedDict):
    """Size of one index on an inventory table, in bytes."""

    table: str
    index: str
    method: str
    bytes: int


class ProbeReport(TypedDict):
    """The full probe result written to ``probes/out/``."""

    measured_at: str
    server_version: str
    database_bytes: int
    tablespace_default_bytes: int
    soft_limit_bytes: int
    soft_limit_headroom_bytes: int
    missing_inventory_tables: list[str]
    tables: list[TableSizes]
    indexes: list[IndexSize]
    notes: list[str]


NOTES: Final[tuple[str, ...]] = (
    "The Supabase plan and compute size (D-8) are not visible from SQL. The owner records them.",
    "Free disk on the host is not visible from SQL. Record the Supabase disk figure at the same time.",
)


def read_database_url(env_file: Path) -> str | None:
    """Return the ``DATABASE_URL`` value from ``env_file``, or ``None`` if absent."""
    if not env_file.is_file():
        return None
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        key, sep, value = raw.partition("=")
        if sep and key.strip() == DATABASE_URL_KEY:
            return value.strip().strip("\"'")
    return None


def to_libpq_url(sqlalchemy_url: str) -> str:
    """Drop the SQLAlchemy driver suffix so psycopg accepts the URL."""
    return sqlalchemy_url.replace("postgresql+psycopg://", "postgresql://", 1)


def fetch_tables(conn: psycopg.Connection[tuple[object, ...]]) -> list[TableSizes]:
    """Return the size figures of every public table, largest first."""
    rows = conn.execute(TABLE_SQL).fetchall()
    return [
        TableSizes(
            table=str(row[0]),
            row_estimate=int(row[1]),
            total_bytes=int(row[2]),
            heap_bytes=int(row[3]),
            index_bytes=int(row[4]),
            toast_bytes=int(row[5]),
        )
        for row in rows
    ]


def fetch_indexes(conn: psycopg.Connection[tuple[object, ...]]) -> list[IndexSize]:
    """Return the size of every index on an inventory table, largest first."""
    rows = conn.execute(INDEX_SQL, (list(INVENTORY_TABLES),)).fetchall()
    return [
        IndexSize(table=str(row[0]), index=str(row[1]), method=str(row[2]), bytes=int(row[3]))
        for row in rows
    ]


def assert_read_only(conn: psycopg.Connection[tuple[object, ...]]) -> None:
    """Stop the probe when the session is not read-only."""
    mode = conn.execute("SHOW transaction_read_only").fetchone()
    if mode is None or str(mode[0]) != "on":
        raise RuntimeError("session is not read-only; refusing to measure")


def collect(url: str, measured_at: dt.datetime) -> ProbeReport:
    """Connect read-only, measure the database, and return the report."""
    with psycopg.connect(url, autocommit=False) as conn:
        conn.read_only = True
        conn.execute(f"SET LOCAL statement_timeout = {STATEMENT_TIMEOUT_MS}")
        assert_read_only(conn)
        version, database_bytes, tablespace_bytes = conn.execute(DATABASE_SQL).fetchone() or (
            "unknown",
            0,
            0,
        )
        tables = fetch_tables(conn)
        indexes = fetch_indexes(conn)
    measured = {row["table"] for row in tables}
    missing = [name for name in INVENTORY_TABLES if name not in measured]
    return ProbeReport(
        measured_at=measured_at.isoformat(timespec="seconds"),
        server_version=str(version),
        database_bytes=int(database_bytes),
        tablespace_default_bytes=int(tablespace_bytes),
        soft_limit_bytes=DB_SOFT_LIMIT_BYTES,
        soft_limit_headroom_bytes=DB_SOFT_LIMIT_BYTES - int(database_bytes),
        missing_inventory_tables=missing,
        tables=tables,
        indexes=indexes,
        notes=list(NOTES),
    )


def write_report(report: ProbeReport, out_dir: Path, measured_at: dt.datetime) -> Path:
    """Write ``report`` as JSON into ``out_dir`` and return the file path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"measure-{measured_at.date().isoformat()}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return path


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description="Read-only size probe for the static content offload.")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "out")
    parser.add_argument("--env-file", type=Path, default=PROBE_ENV_DEFAULT)
    return parser.parse_args(argv)


def run(args: argparse.Namespace, measured_at: dt.datetime) -> int:
    """Run the probe with parsed arguments and return the process exit code."""
    url = read_database_url(args.env_file)
    if url is None:
        print(f"probe env missing or has no {DATABASE_URL_KEY}: {args.env_file}", file=sys.stderr)
        return EXIT_NO_PROBE_ENV
    try:
        report = collect(to_libpq_url(url), measured_at)
    except (psycopg.Error, RuntimeError) as err:
        detail = err.sqlstate if isinstance(err, psycopg.Error) else None
        print(f"probe failed: {type(err).__name__} (sqlstate {detail})", file=sys.stderr)
        return EXIT_PROBE_FAILED
    path = write_report(report, args.out, measured_at)
    missing = report["missing_inventory_tables"]
    print(
        f"wrote {path}; database {report['database_bytes']} bytes; "
        f"headroom {report['soft_limit_headroom_bytes']} bytes; "
        f"missing inventory tables: {', '.join(missing) or 'none'}"
    )
    return EXIT_MISSING_INVENTORY if missing else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point."""
    measured_at = dt.datetime.now(dt.UTC)
    return run(parse_args(argv), measured_at)


if __name__ == "__main__":
    raise SystemExit(main())
