"""AST helpers and layout rules for the feature folders (C1).

The helpers walk the import graph without importing ``app``. They are pure
stdlib: no database fixture. The layout checker enforces the feature layout
of 00-architecture.md: invariant I1 (root flatness) and invariant I2
(dependency direction).
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple

API_ROOT = Path(__file__).resolve().parent.parent
APP_ROOT = API_ROOT / "app"
FEATURES_ROOT = APP_ROOT / "features"

ROOT_FILES = frozenset({"__init__.py", "router.py", "dependencies.py", "tasks.py"})
LAYER_FILES = frozenset({"controller.py", "service.py", "repository.py"})
LAYER_PACKAGES = frozenset({"controllers", "services", "repositories", "domain", "adapters"})
_NAMED_LAYERS = {
    "controller": "controller",
    "controllers": "controller",
    "service": "service",
    "services": "service",
    "repository": "repository",
    "repositories": "repository",
    "domain": "domain",
    "adapters": "adapter",
    "router": "router",
}
_SUFFIX_LAYERS = (
    ("_controllers", "controller"),
    ("_controller", "controller"),
    ("_services", "service"),
    ("_service", "service"),
    ("_repositories", "repository"),
    ("_repository", "repository"),
)


class LayoutViolation(NamedTuple):
    """One violation: the module path under the features folder, and the rule it breaks (I1 or I2)."""

    module: str
    rule: str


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


def parse_imports(text: str, own: str, is_init: bool, filename: str) -> list[tuple[int, str]]:
    """Return (line, dotted_name) for every import in ``text``, relative imports resolved against ``own``."""
    tree = ast.parse(text, filename=filename)
    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_relative(own, is_init, node.level, node.module) if node.level else (node.module or "")
            imports.extend((node.lineno, f"{base}.{alias.name}" if base else alias.name) for alias in node.names)
    return imports


def module_imports(path: Path, source: str | None = None) -> list[tuple[int, str]]:
    """Return (line, dotted_name) for every import anywhere in `path`'s tree.

    Walks the whole function body, so a function-level import and one guarded by
    ``if TYPE_CHECKING:`` both count. One entry per imported name; relative
    imports are resolved to their absolute dotted path using `path`'s position
    under the API package root. `source` lets a test supply in-memory source
    for a `path` that need not exist on disk; real callers pass only `path`.
    """
    text = path.read_text(encoding="utf8") if source is None else source
    return parse_imports(text, module_name_of(path), path.name == "__init__.py", str(path))


def layer_of_name(name: str) -> str | None:
    """Return the layer a folder or module name stands for, singular or plural, or None."""
    stem = name.removesuffix(".py")
    if stem in _NAMED_LAYERS:
        return _NAMED_LAYERS[stem]
    for suffix, layer in _SUFFIX_LAYERS:
        if stem.endswith(suffix):
            return layer
    return None


def closest_layer(parts: tuple[str, ...]) -> str | None:
    """Return the layer of the name nearest the module in ``parts``, or None when no name stands for one."""
    for part in reversed(parts):
        layer = layer_of_name(part)
        if layer is not None:
            return layer
    return None


def _module_key(features_root: Path, path: Path) -> str:
    """Return the path of ``path`` under the features folder, posix-style, as allow-lists key it."""
    return path.relative_to(features_root).as_posix()


def _dotted(features_root: Path, path: Path) -> str:
    """Return the absolute dotted name of ``path`` below the features folder."""
    parts = path.relative_to(features_root).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(("app", "features", *parts))


def _feature_parts(features_root: Path, path: Path) -> tuple[str, ...]:
    """Return the path parts of ``path`` below its feature folder, without the suffix and ``__init__``."""
    parts = path.relative_to(features_root).with_suffix("").parts[1:]
    return parts[:-1] if parts and parts[-1] == "__init__" else parts


def _module_index(features_root: Path) -> dict[str, Path]:
    """Map the dotted name of every module under the features folder to its path."""
    return {
        _dotted(features_root, path): path for path in features_root.rglob("*.py") if "__pycache__" not in path.parts
    }


def _resolve(dotted: str, index: dict[str, Path]) -> Path | None:
    """Return the path of the longest prefix of ``dotted`` that is a known module, or None."""
    parts = dotted.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in index:
            return index[candidate]
        parts.pop()
    return None


def _imports_of(features_root: Path, path: Path) -> list[str]:
    """Return every absolute dotted import in ``path``, relative imports resolved."""
    return [
        dotted
        for _line, dotted in parse_imports(
            path.read_text(encoding="utf8"),
            _dotted(features_root, path),
            path.name == "__init__.py",
            str(path),
        )
    ]


def _controller_breaks(target_layers: set[str]) -> bool:
    """Controllers import services, not repositories or adapters (I2)."""
    return bool(target_layers & {"repository", "adapter"})


def _service_breaks(target_layers: set[str]) -> bool:
    """Services import no controller or router (I2)."""
    return bool(target_layers & {"controller", "router"})


def _repository_breaks(target_layers: set[str]) -> bool:
    """Repositories and domain import no service or controller (I2)."""
    return bool(target_layers & {"service", "controller"})


_DIRECTION_RULES: dict[str, Callable[[set[str]], bool]] = {
    "controller": _controller_breaks,
    "service": _service_breaks,
    "repository": _repository_breaks,
    "domain": _repository_breaks,
}


def _root_file_allowed(name: str) -> bool:
    """True when a file at a feature root is one that I1 allows."""
    return name in ROOT_FILES or name in LAYER_FILES


def _duplicate_layer_violation(entry: Path, key: str, claimed: set[str]) -> list[LayoutViolation]:
    """Flag the second unit that stands for one layer name at the same root (I1)."""
    layer = layer_of_name(entry.name)
    if layer is None or layer == "router":
        return []
    if layer in claimed:
        return [LayoutViolation(key, "I1")]
    claimed.add(layer)
    return []


def _entry_violations(entry: Path, features_root: Path, claimed: set[str]) -> list[LayoutViolation]:
    """Return the I1 violations of one entry at a root: a stray module, or a second unit for one layer."""
    if entry.name == "__pycache__":
        return []
    if entry.is_dir() and entry.name not in LAYER_PACKAGES:
        return _root_violations(entry, features_root)
    key = _module_key(features_root, entry)
    if entry.is_file() and entry.suffix == ".py" and not _root_file_allowed(entry.name):
        return [LayoutViolation(key, "I1")]
    return _duplicate_layer_violation(entry, key, claimed)


def _root_violations(folder: Path, features_root: Path) -> list[LayoutViolation]:
    """Flag each module at a feature or sub-domain root that I1 does not allow, recursing into sub-domains."""
    claimed: set[str] = set()
    violations: list[LayoutViolation] = []
    for entry in sorted(folder.iterdir()):
        violations.extend(_entry_violations(entry, features_root, claimed))
    return violations


def _target_layers(features_root: Path, path: Path, index: dict[str, Path]) -> set[str]:
    """Return the layers of the feature modules that ``path`` imports, resolved through ``index``."""
    layers: set[str] = set()
    for dotted in _imports_of(features_root, path):
        target = _resolve(dotted, index)
        layer = closest_layer(_feature_parts(features_root, target)) if target is not None else None
        if layer is not None:
            layers.add(layer)
    return layers


def _direction_violations(features_root: Path, feature_dir: Path, index: dict[str, Path]) -> list[LayoutViolation]:
    """Flag each module whose imports reach a layer its own layer may not import (I2)."""
    violations: list[LayoutViolation] = []
    for path in sorted(feature_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rule = _DIRECTION_RULES.get(closest_layer(_feature_parts(features_root, path)) or "")
        if rule is not None and rule(_target_layers(features_root, path, index)):
            violations.append(LayoutViolation(_module_key(features_root, path), "I2"))
    return violations


def layout_violations(features_root: Path, feature: str) -> list[LayoutViolation]:
    """Return the sorted I1 and I2 violations of one feature folder under ``features_root``."""
    feature_dir = features_root / feature
    found = _root_violations(feature_dir, features_root)
    found += _direction_violations(features_root, feature_dir, _module_index(features_root))
    return sorted(set(found))


def feature_names(features_root: Path) -> list[str]:
    """Return the sorted names of the feature folders under ``features_root``."""
    return sorted(p.name for p in features_root.iterdir() if p.is_dir() and p.name != "__pycache__")


# One letter names the work package family, then a number and an optional chapter letter (D16b, K3L).
# F is features-layering, D is document-resolution. V, S, L and K are the document-view chapter families:
# view (V), summary (S), localisation (L) and category (K).
_OWNER_CODE = r"[FDVSLK]\d{1,2}[A-Za-z]?"
_INVENTORY_ROW = re.compile(rf"^\| `([^`]+\.py)` \| ([a-z]+) \| (.+) \| ({_OWNER_CODE}) \| (\d+) \| (yes|no) \|$")


def _inventory_modules(inventory_text: str) -> list[str]:
    """Return the module path of every row in the ``## Modules`` table, in file order."""
    modules: list[str] = []
    in_table = False
    for line in inventory_text.splitlines():
        if line.startswith("## "):
            in_table = line == "## Modules"
            continue
        match = _INVENTORY_ROW.match(line) if in_table else None
        if match is not None:
            modules.append(match.group(1))
    return modules


def inventory_problems(inventory_text: str, modules: Iterable[str]) -> list[str]:
    """Return one problem per module without a row, per row for an unknown module, and per duplicate row."""
    wanted = set(modules)
    listed = _inventory_modules(inventory_text)
    problems = [f"unmapped: {module}" for module in sorted(wanted - set(listed))]
    problems += [f"unknown: {module}" for module in sorted(set(listed) - wanted)]
    duplicates = sorted(module for module, count in Counter(listed).items() if count > 1)
    return problems + [f"duplicate: {module}" for module in duplicates]


def feature_modules(features_root: Path) -> list[str]:
    """Return the posix paths, relative to ``features_root``, of every Python module under it."""
    return sorted(
        _module_key(features_root, path) for path in features_root.rglob("*.py") if "__pycache__" not in path.parts
    )
