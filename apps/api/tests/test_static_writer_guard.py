"""Writer guard (S10): a write route to a static column goes through ``StaticContentStore``.

The guard walks the write routes with the stdlib ``ast`` module. It never imports ``app``, so it needs no database
and makes no network call (INV-8). The column list comes from the inventory in
``.plans/static-content-offload/00-architecture.md``. Route labels name the route as its controller declares it,
relative to the machine router that mounts it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

import pytest

from layout_ast import APP_ROOT

STATIC_COLUMNS: frozenset[str] = frozenset(
    {
        "raw_payload",
        "description_i18n",
        "payload",
        "excerpt",
        "condition",
        "evidence",
        "adjudication",
        "text",
        "notes_i18n",
    }
)
"""Column names of the architecture inventory that hold static payloads."""

ORM_WRITE_CLASSES: frozenset[str] = frozenset(
    {
        "CatalogueService",
        "DiscoveryClaim",
        "DiscoveryCandidateMention",
        "DiscoveryCandidateEdge",
        "ResolutionDecision",
        "CandidateSearchText",
        "Document",
        "DocumentRequirement",
    }
)
"""ORM classes whose constructor keywords write a column."""


@dataclass(frozen=True, slots=True)
class WriteUnit:
    """A module under ``app/`` that holds the column writes of the routes in ``routes``.

    ``columns`` lists the static columns the module still writes inline. A module with columns is an expand-step
    dual write, owned by ``owner``. A module with none passes the walk outright.
    """

    module: str
    routes: tuple[str, ...]
    owner: str
    columns: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        """Return the routes of the unit, joined for a failure message."""
        return ", ".join(self.routes)


WRITE_UNITS: tuple[WriteUnit, ...] = (
    WriteUnit(
        module="features/discovery/services/catalogue_upsert.py",
        routes=("POST /catalogue/batch",),
        owner="S2",
        columns=("description_i18n", "raw_payload"),
    ),
    WriteUnit(
        module="features/discovery/services/claim.py",
        routes=("POST /claims",),
        owner="S3",
        columns=("payload",),
    ),
    WriteUnit(
        module="features/discovery/services/mention_rows.py",
        routes=("POST /candidates/mentions",),
        owner="S6",
        columns=("condition", "excerpt"),
    ),
    WriteUnit(
        module="features/discovery/domain/edge_rows.py",
        routes=("POST /candidates/edges",),
        owner="S6",
        columns=("condition", "excerpt"),
    ),
    WriteUnit(
        module="features/search/repositories/search.py",
        routes=("POST /embeddings/complete",),
        owner="S5",
        columns=("text",),
    ),
    WriteUnit(
        module="features/documents/services/promotion.py",
        routes=(
            "PUT /api/v1/suggestions/{suggestion_id}/vote",
            "POST /translations/complete",
            "POST /resolution/summary/complete",
        ),
        owner="S7",
        columns=("description_i18n", "notes_i18n"),
    ),
    WriteUnit(
        module="features/resolution/services/decisions.py",
        routes=("POST /resolution/complete",),
        owner="S4",
    ),
)


class InlineWrite(NamedTuple):
    """One write of a static column that the walk found in a module."""

    origin: str
    line: int
    column: str


def inline_writes(source: str, origin: str) -> list[InlineWrite]:
    """Return the writes of static columns in ``source``, in line order, labelled with ``origin``."""
    raise NotImplementedError


def check_route(source: str, route: str) -> None:
    """Fail with one line per inline write, naming the route and the column."""
    writes = inline_writes(source, route)
    assert not writes, "; ".join(
        f"{write.origin} writes {write.column} inline at line {write.line}" for write in writes
    )


def _app_writes() -> list[InlineWrite]:
    """Return the writes of static columns in every module under ``app/``."""
    paths = sorted(path for path in APP_ROOT.rglob("*.py") if "__pycache__" not in path.parts)
    return [
        write
        for path in paths
        for write in inline_writes(path.read_text(encoding="utf8"), path.relative_to(APP_ROOT).as_posix())
    ]


@pytest.mark.parametrize("unit", WRITE_UNITS, ids=[unit.module for unit in WRITE_UNITS])
def test_every_write_route_writes_listed_columns_through_store(unit: WriteUnit) -> None:
    """Each write route passes the walk: its module writes no static column inline."""
    check_route((APP_ROOT / unit.module).read_text(encoding="utf8"), unit.label)


def test_route_writing_listed_column_inline_fails_guard() -> None:
    """A module that assigns a static column inline fails the walk, and the message names the column and the route."""
    fixture = "def store(row, body):\n    row.raw_payload = body\n"
    with pytest.raises(AssertionError, match=r"POST /fixture writes raw_payload inline at line 2"):
        check_route(fixture, "POST /fixture")


def test_no_module_outside_the_write_units_writes_a_listed_column() -> None:
    """Every module that writes a static column is listed in ``WRITE_UNITS``, so no new writer skips the guard."""
    writers = {write.origin for write in _app_writes()}
    unlisted = sorted(writers - {unit.module for unit in WRITE_UNITS})
    assert not unlisted, unlisted
