"""Print the REGION jurisdiction UUID of a federal state, for ``STATE_JURISDICTION_IDS``.

Run from ``apps/api`` (uses ``DATABASE_URL`` from the environment):

  python -m scripts.print_jurisdiction_id 09
  python -m scripts.print_jurisdiction_id all

A two-digit state code prints the id of its REGION row. ``all`` prints a JSON object from
state code to id for the sixteen states, 01 to 16. A run that fails prints nothing on stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from collections.abc import Sequence

from app.db import SessionLocal
from app.models.jurisdiction import Jurisdiction, JurisdictionKind
from sqlalchemy import select
from sqlalchemy.orm import Session

ALL = "all"
STATE_CODES = tuple(f"{number:02d}" for number in range(1, 17))
_TWO_DIGITS = re.compile(r"\d{2}")


def main(argv: Sequence[str] | None = None) -> None:
    """Look up the REGION ids of the target and print them; exit 1 when a state code has no row."""
    target = _parser().parse_args(argv).target
    codes = STATE_CODES if target == ALL else (target,)
    with SessionLocal() as session:
        found = _region_ids(session, codes)
    missing = [code for code in codes if code not in found]
    if missing:
        print(f"print_jurisdiction_id: no REGION row for state code {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({code: str(found[code]) for code in codes}) if target == ALL else str(found[target]))


def _parser() -> argparse.ArgumentParser:
    """Return the parser that takes one target: a two-digit state code or ``all``."""
    parser = argparse.ArgumentParser(prog="print_jurisdiction_id")
    parser.add_argument("target", type=_target, help="two-digit state code, or all")
    return parser


def _target(value: str) -> str:
    """Accept ``all`` or exactly two digits; any other value is a usage error."""
    if value == ALL or _TWO_DIGITS.fullmatch(value):
        return value
    raise argparse.ArgumentTypeError(f"expected a two-digit state code or all, got {value!r}")


def _region_ids(session: Session, codes: Sequence[str]) -> dict[str, uuid.UUID]:
    """Return the id of each REGION row whose code is one of ``codes``."""
    rows = session.execute(
        select(Jurisdiction.code, Jurisdiction.id).where(
            Jurisdiction.kind == JurisdictionKind.REGION,
            Jurisdiction.code.in_(codes),
        )
    ).all()
    return {code: region_id for code, region_id in rows if code is not None}


if __name__ == "__main__":
    main()
