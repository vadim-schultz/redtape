"""Writer guard (S10): a write route to a static column goes through ``StaticContentStore``.

The guard walks the write routes with the stdlib ``ast`` module. It never imports ``app``, so it needs no database
and makes no network call (INV-8). The column list comes from the inventory in
``.plans/static-content-offload/00-architecture.md``. Route labels name the route as its controller declares it,
relative to the machine router that mounts it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import NamedTuple, TypeGuard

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
        "SearchText",  # the alias that features/search/repositories/search.py imports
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


class _Hit(NamedTuple):
    """A static column that one node writes, before the walk names the module it came from."""

    line: int
    column: str


def inline_writes(source: str, origin: str) -> list[InlineWrite]:
    """Return the writes of static columns in ``source``, in line order, labelled with ``origin``."""
    tree = ast.parse(source)
    hits = sorted(hit for node in ast.walk(tree) for hit in _writes_of(node))
    return [InlineWrite(origin, hit.line, hit.column) for hit in hits]


def _writes_of(node: ast.AST) -> list[_Hit]:
    """Return the ``(line, column)`` writes that ``node`` makes, when it is an assignment or a call."""
    match node:
        case ast.Assign(targets=targets, value=value):
            return _assignment_writes(targets, value, node.lineno)
        case ast.AugAssign(target=target) | ast.AnnAssign(target=target):
            return _attribute_writes([target], node.lineno)
        case ast.Call():
            return _call_writes(node)
        case _:
            return []


def _assignment_writes(targets: list[ast.expr], value: ast.expr | None, line: int) -> list[_Hit]:
    """Return the attribute writes of an assignment, and the columns keyed in a dict bound to ``values``."""
    writes = _attribute_writes(targets, line)
    if _binds_values_dict(targets, value):
        writes += [_Hit(line, column) for column in _dict_columns(value)]
    return writes


def _binds_values_dict(targets: list[ast.expr], value: ast.expr | None) -> TypeGuard[ast.Dict]:
    """Return whether ``value`` is a dict literal bound to the name ``values``, the shape of an upsert payload."""
    return isinstance(value, ast.Dict) and any(
        isinstance(target, ast.Name) and target.id == "values" for target in targets
    )


def _attribute_writes(targets: list[ast.expr], line: int) -> list[_Hit]:
    """Return a hit for each target that assigns an attribute named as a static column."""
    return [
        _Hit(line, target.attr)
        for target in _flatten(targets)
        if isinstance(target, ast.Attribute) and target.attr in STATIC_COLUMNS
    ]


def _flatten(targets: list[ast.expr]) -> list[ast.expr]:
    """Return the assignment targets with tuple and list unpacking expanded."""
    flat: list[ast.expr] = []
    for target in targets:
        if isinstance(target, (ast.Tuple, ast.List)):
            flat.extend(_flatten(list(target.elts)))
        else:
            flat.append(target)
    return flat


def _call_writes(call: ast.Call) -> list[_Hit]:
    """Return the static columns that ``call`` writes through keywords, when it builds or inserts an ORM row."""
    if _written_model(call.func) not in ORM_WRITE_CLASSES:
        return []
    return [
        _Hit(call.lineno, keyword.arg)
        for keyword in call.keywords
        if keyword.arg is not None and keyword.arg in STATIC_COLUMNS
    ]


def _written_model(func: ast.expr) -> str:
    """Return the ORM class a call writes: the class of a constructor, or the model of ``insert(Model).values``."""
    match func:
        case ast.Name(id=name):
            return name
        case ast.Attribute(attr="values", value=ast.Call(args=[ast.Name(id=model), *_])):
            return model
        case _:
            return ""


def _dict_columns(node: ast.Dict) -> list[str]:
    """Return the string keys of ``node`` that name a static column."""
    return [
        key.value
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str) and key.value in STATIC_COLUMNS
    ]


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


def _unit_param(unit: WriteUnit) -> pytest.ParameterSet:
    """Return the case for ``unit``; a unit that still dual-writes is an expected failure of its owner.

    The expectation is strict. When the owner removes the write, the case passes, the strict marker fails the
    run, and the owner removes the expectation in the same change.
    """
    if not unit.columns:
        return pytest.param(unit, id=unit.module)
    reason = (
        f"{unit.owner} still writes {', '.join(unit.columns)} inline during expand (dual write); "
        f"{unit.owner} owns the route and removes the write when S14 drops the column"
    )
    marker = pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)
    return pytest.param(unit, id=unit.module, marks=marker)


@pytest.mark.parametrize("unit", [_unit_param(unit) for unit in WRITE_UNITS])
def test_every_write_route_writes_listed_columns_through_store(unit: WriteUnit) -> None:
    """Each write route passes the walk, or its owner's expand write is recorded as an expected failure."""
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
