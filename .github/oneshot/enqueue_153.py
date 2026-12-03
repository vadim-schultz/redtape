"""One-shot: queue the snapshot rows that have no llm_extract task under the llama key (queue-drain D5).

Runs on a GitHub Actions runner only, from a branch that holds no other change. It reads the
catalogue rows with an html_snapshot and no llm_extract task, through a read-only transaction. It
refuses to enqueue unless exactly EXPECTED rows are selected and each has a newest snapshot. It
prints counts only: no row id, connection string or key.
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import create_engine, text

from discovery_ingest.client import DiscoveryIngestClient
from discovery_ingest.config import load_ingest_settings
from discovery_ingest.latest_snapshots import latest_snapshots
from discovery_ingest.operations.requeue import Counts, enqueue_counted
from discovery_ingest.worker.llm_enqueue import llm_extract_request, llm_input_key

MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
EXPECTED = 153
SELECT_ROWS = """
SELECT DISTINCT a.catalogue_service_id::text
FROM discovery_artifact a
WHERE a.kind = 'html_snapshot'
  AND NOT EXISTS (
    SELECT 1 FROM discovery_task t
    WHERE t.catalogue_service_id = a.catalogue_service_id AND t.kind = 'llm_extract'
  )
"""


def sync_url(raw: str) -> str:
    """Return ``raw`` with the psycopg3 driver named, whichever form the secret uses."""
    for prefix in ("postgres://", "postgresql://"):
        if raw.startswith(prefix):
            return "postgresql+psycopg://" + raw[len(prefix) :]
    return raw


def selected_ids() -> set[str]:
    """Return the catalogue ids of the rows to queue, read in a read-only transaction."""
    engine = create_engine(sync_url(os.environ["DATABASE_URL"]))
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            return {row[0] for row in conn.execute(text(SELECT_ROWS))}
    finally:
        engine.dispose()


def main() -> int:
    """Select the rows, refuse unless they match EXPECTED, then enqueue them and print the counts."""
    wanted = selected_ids()
    print(f"rows_without_llm_extract={len(wanted)}", flush=True)
    client = DiscoveryIngestClient.from_settings(load_ingest_settings())
    try:
        rows = [a for a in latest_snapshots(client, None, 100_000) if str(a.catalogue_service_id) in wanted]
        if len(wanted) != EXPECTED or len(rows) != EXPECTED:
            print(f"refused: {len(wanted)} rows selected, {len(rows)} newest snapshots, expected {EXPECTED}")
            return 1
        counts = Counts(pages=len(rows))
        for artifact in rows:
            enqueue_counted(client, llm_extract_request(artifact, MODEL), counts)
        print(
            f"key={llm_input_key(MODEL)} pages={counts.pages} queued={counts.queued} "
            f"already_queued={counts.already_queued} failed={counts.failed}",
            flush=True,
        )
        return 0 if counts.failed == 0 else 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
