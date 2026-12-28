"""Copy the static blobs that cannot be fetched again to a second bucket (D-7).

Reads go to the primary bucket through the object store port. Writes go only to the backup bucket, which the
``STATIC_BACKUP_*`` environment variables name. The run refuses to start when the backup bucket is the primary one.
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from app.config import settings
from app.db import SessionLocal
from app.shared.object_store import ObjectNotFoundError, ObjectStore, S3Config, S3ObjectStore
from app.shared.object_store.provider import require_object_store

from scripts.static_content_sources import POINTER_SOURCES, PointerSource
from scripts.sweep_static_content import iter_reference_batches

BACKUP_CONTENT_TYPE: Final = "application/octet-stream"
"""Pointer rows carry no content type, so every backup object is stored as opaque bytes."""

REQUIRED_ENV: Final = (
    "STATIC_BACKUP_BUCKET",
    "STATIC_BACKUP_ENDPOINT_URL",
    "STATIC_BACKUP_ACCESS_KEY_ID",
    "STATIC_BACKUP_SECRET_ACCESS_KEY",
)


class CopyOutcome(StrEnum):
    """What the backup did with one key."""

    COPIED = "copied"
    PRESENT = "present"
    MISSING = "missing"


@dataclass(frozen=True, slots=True)
class BackupReport:
    """Counts of one backup run, by outcome."""

    copied: int
    already_present: int
    missing_on_primary: int


def backup_config(env: Mapping[str, str]) -> S3Config:
    """Return the backup bucket's configuration; raise ``SystemExit`` when a required variable is unset."""
    missing = [name for name in REQUIRED_ENV if not env.get(name)]
    if missing:
        raise SystemExit(f"backup: missing environment variables: {', '.join(missing)}")
    return S3Config(
        bucket=env["STATIC_BACKUP_BUCKET"],
        access_key_id=env["STATIC_BACKUP_ACCESS_KEY_ID"],
        secret_access_key=env["STATIC_BACKUP_SECRET_ACCESS_KEY"],
        region=env.get("STATIC_BACKUP_REGION") or "auto",
        endpoint_url=env["STATIC_BACKUP_ENDPOINT_URL"],
    )


def refuse_primary_bucket(config: S3Config) -> None:
    """Raise ``SystemExit`` when the backup bucket is the primary bucket, so that the copy cannot touch it."""
    same_bucket = config.bucket == settings.object_store_bucket
    same_endpoint = config.endpoint_url == settings.object_store_endpoint_url
    if same_bucket and same_endpoint:
        raise SystemExit("backup: the backup bucket is the primary bucket; refusing to start")


def copy_one(key: str, primary: ObjectStore, backup: ObjectStore) -> CopyOutcome:
    """Copy one object unless the backup already holds it; a key with no primary object is reported missing."""
    if backup.exists(key):
        return CopyOutcome.PRESENT
    try:
        body = primary.get(key)
    except ObjectNotFoundError:
        return CopyOutcome.MISSING
    backup.put(key, body, BACKUP_CONTENT_TYPE)
    return CopyOutcome.COPIED


def copy_sources(sources: Sequence[PointerSource], primary: ObjectStore, backup: ObjectStore) -> BackupReport:
    """Copy every key that the non-refetchable ``sources`` reference, and count the outcomes."""
    outcomes: Counter[CopyOutcome] = Counter()
    with SessionLocal() as session:
        for batch in iter_reference_batches(session, sources):
            outcomes.update(copy_one(key, primary, backup) for key in batch)
    return BackupReport(
        copied=outcomes[CopyOutcome.COPIED],
        already_present=outcomes[CopyOutcome.PRESENT],
        missing_on_primary=outcomes[CopyOutcome.MISSING],
    )


def format_report(report: BackupReport) -> str:
    """Return the backup run as one line of counts."""
    return (
        f"backup: copied {report.copied}; already present {report.already_present}; "
        f"missing on primary {report.missing_on_primary}"
    )


def main() -> int:
    """Copy the non-refetchable kinds to the backup bucket; exit 1 when a pointer has no blob on the primary."""
    config = backup_config(os.environ)
    refuse_primary_bucket(config)
    primary = require_object_store()
    backup = S3ObjectStore.from_config(config)
    sources = tuple(source for source in POINTER_SOURCES if not source.refetchable)
    report = copy_sources(sources, primary, backup)
    print(format_report(report))
    return 1 if report.missing_on_primary else 0


if __name__ == "__main__":
    sys.exit(main())
