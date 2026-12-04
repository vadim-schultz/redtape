"""AST helpers shared by the layering guards (C1).

The helpers walk the import graph of ``apps/api/app`` without importing it.
They are pure stdlib: no database fixture and no import of ``app``.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

API_ROOT = Path(__file__).resolve().parent.parent
APP_ROOT = API_ROOT / "app"


class LayoutViolation(NamedTuple):
    """One violation: the module path under the features folder, and the rule it breaks (I1 or I2)."""

    module: str
    rule: str


def layout_violations(features_root: Path, feature: str) -> list[LayoutViolation]:
    """Return the sorted I1 and I2 violations of one feature folder under ``features_root``."""
    raise NotImplementedError("the layout checker lands in the green step")


def module_name_of(path: Path) -> str:
    """Return the dotted module name `path` would have when imported, e.g. app.schema.discovery.read."""
    rel = path.relative_to(APP_ROOT.parent)
    parts = list(rel.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _resolve_relative(own_dotted: str, is_init: bool, level: int, module: str | None) -> str:
    """Resolve a relative ``from`` import to its absolute dotted path given the importing module's own name."""
    parts = own_dotted.split(".")
    package_parts = parts if is_init else parts[:-1]
    extra_drop = level - 1
    if extra_drop:
        package_parts = package_parts[: len(package_parts) - extra_drop] if extra_drop <= len(package_parts) else []
    prefix = ".".join(package_parts)
    if module:
        return f"{prefix}.{module}" if prefix else module
    return prefix


def module_imports(path: Path, source: str | None = None) -> list[tuple[int, str]]:
    """Return (line, dotted_name) for every import anywhere in `path`'s tree.

    Walks the whole function body, so a function-level import and one guarded by
    ``if TYPE_CHECKING:`` both count. One entry per imported name; relative
    imports are resolved to their absolute dotted path using `path`'s position
    under the API package root. `source` lets a test supply in-memory source
    for a `path` that need not exist on disk; real callers pass only `path`.
    """
    text = path.read_text(encoding="utf8") if source is None else source
    tree = ast.parse(text, filename=str(path))
    own = module_name_of(path)
    is_init = path.name == "__init__.py"
    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_relative(own, is_init, node.level, node.module) if node.level else (node.module or "")
            imports.extend((node.lineno, f"{base}.{alias.name}" if base else alias.name) for alias in node.names)
    return imports
