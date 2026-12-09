"""Layout guards for the feature folders: root flatness and dependency direction (C1)."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest

from layout_ast import (
    FEATURES_ROOT,
    LayoutViolation,
    feature_modules,
    feature_names,
    inventory_problems,
    layout_violations,
)

ALLOW_LIST_DIR = Path(__file__).resolve().parent / "feature_layout"
REPO_ROOT = Path(__file__).resolve().parents[3]
INVENTORY = REPO_ROOT / ".plans" / "features-layering" / "inventory.md"
LIVE_DOCS = (
    "docs/operations/discovery-layer.md",
    "docs/operations/candidate-view.md",
    "docs/planning/STATUS.md",
    "docs/planning/directions/backend-api/03-auth-and-roles.md",
    "docs/planning/directions/data-model-migrations/04-openplz-location-import.md",
)
LEGACY_SECTION = "## Legacy paths for Z1"


def _write_feature(features_root: Path, files: dict[str, str]) -> None:
    """Write a synthetic ``synth`` feature folder under ``features_root``."""
    for rel, text in files.items():
        target = features_root / "synth" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf8")


def _conforming_files() -> dict[str, str]:
    """Return the files of a feature that follows every layout rule."""
    return {
        "__init__.py": "",
        "router.py": "from app.features.synth.controller import handler\n",
        "dependencies.py": "",
        "controller.py": "from app.features.synth.service import SynthService\n",
        "service.py": "from app.features.synth.repository import SynthRepository\n",
        "repository.py": "from sqlalchemy import select\n",
    }


def test_conforming_synthetic_feature_passes(tmp_path: Path) -> None:
    """A feature with only allowed root files and one unit per layer, each importing the right layer, passes."""
    _write_feature(tmp_path, _conforming_files())

    assert layout_violations(tmp_path, "synth") == []


def test_extra_root_module_is_flagged(tmp_path: Path) -> None:
    """A module at the feature root that I1 does not allow is flagged as I1."""
    _write_feature(tmp_path, {**_conforming_files(), "helpers.py": "X = 1\n"})

    assert LayoutViolation("synth/helpers.py", "I1") in layout_violations(tmp_path, "synth")


def test_controller_importing_repository_is_flagged(tmp_path: Path) -> None:
    """A controller that imports a repository is flagged as I2."""
    files = {**_conforming_files(), "controller.py": "from app.features.synth.repository import SynthRepository\n"}
    _write_feature(tmp_path, files)

    assert LayoutViolation("synth/controller.py", "I2") in layout_violations(tmp_path, "synth")


def test_service_importing_controller_is_flagged(tmp_path: Path) -> None:
    """A service that imports a controller is flagged as I2."""
    files = {**_conforming_files(), "service.py": "from app.features.synth.controller import handler\n"}
    _write_feature(tmp_path, files)

    assert LayoutViolation("synth/service.py", "I2") in layout_violations(tmp_path, "synth")


def test_repository_importing_service_is_flagged(tmp_path: Path) -> None:
    """A repository that imports a service is flagged as I2."""
    files = {**_conforming_files(), "repository.py": "from app.features.synth.service import SynthService\n"}
    _write_feature(tmp_path, files)

    assert LayoutViolation("synth/repository.py", "I2") in layout_violations(tmp_path, "synth")


@pytest.mark.parametrize("feature", feature_names(FEATURES_ROOT))
def test_no_unlisted_layout_violations(feature: str) -> None:
    """No feature has an I1 or I2 violation; no allow-list remains to excuse one (D15)."""
    violations = layout_violations(FEATURES_ROOT, feature)

    assert not violations, violations


def test_inventory_lists_every_feature_module() -> None:
    """Every Python module under app/features has one inventory row with a layer and a target path."""
    problems = inventory_problems(INVENTORY.read_text(encoding="utf8"), feature_modules(FEATURES_ROOT))

    assert problems == []


def test_inventory_rejects_unmapped_module(tmp_path: Path) -> None:
    """An inventory that omits one module makes the check report that module as unmapped (D14)."""
    modules = feature_modules(FEATURES_ROOT)
    omitted = "auth/repository.py"
    rows = "\n".join(
        f"| `{module}` | controller | `{module}` | F04 | 1 | no |" for module in modules if module != omitted
    )
    inventory = tmp_path / "inventory.md"
    inventory.write_text(
        "## Modules\n\n| Module | Layer | Target | Owner | Lines | Over 100 |\n| --- | --- | --- | --- | --- | --- |\n"
        f"{rows}\n",
        encoding="utf8",
    )

    problems = inventory_problems(inventory.read_text(encoding="utf8"), modules)

    assert problems == [f"unmapped: {omitted}"]


def _inventory_text(owner_of: Callable[[str], str]) -> str:
    """Return an inventory with one row per feature module, owned by ``owner_of(module)``."""
    rows = "\n".join(
        f"| `{module}` | {'init' if module.endswith('__init__.py') else 'service'} | `{module}` | "
        f"{owner_of(module)} | 1 | no |"
        for module in feature_modules(FEATURES_ROOT)
    )
    return f"## Modules\n\n| Module | Layer | Target | Owner | Lines | Over 100 |\n| --- | --- | --- | --- | --- | --- |\n{rows}\n"


def test_inventory_row_with_a_document_resolution_owner_is_mapped() -> None:
    """A module of the document-resolution work package has a row owned by D2, and the check accepts it (C-14)."""
    text = _inventory_text(lambda module: "D2" if module.startswith("resolution/") else "F01")

    problems = inventory_problems(text, feature_modules(FEATURES_ROOT))

    assert problems == []


def test_inventory_row_with_an_unknown_owner_code_is_unmapped() -> None:
    """A row whose owner is neither an F-code nor a D-code leaves its module unmapped."""
    module = "resolution/domain/names.py"
    text = _inventory_text(lambda current: "X9" if current == module else "F01")

    problems = inventory_problems(text, feature_modules(FEATURES_ROOT))

    assert problems == [f"unmapped: {module}"]


def test_inventory_row_with_a_document_view_owner_is_mapped() -> None:
    """A module of the document-view work package has a row owned by V1, and the check accepts it (C-5)."""
    text = _inventory_text(lambda module: "V1" if module.startswith("documents/") else "F01")

    problems = inventory_problems(text, feature_modules(FEATURES_ROOT))

    assert problems == []


def test_inventory_row_with_a_lowercase_owner_is_unmapped() -> None:
    """A lowercase owner is not a package code, so its module stays unmapped (pin, C-5)."""
    module = "documents/services/documents.py"
    text = _inventory_text(lambda current: "v1" if current == module else "F01")

    problems = inventory_problems(text, feature_modules(FEATURES_ROOT))

    assert problems == [f"unmapped: {module}"]


def test_feature_layout_allow_lists_are_retired() -> None:
    """The allow-list folder is gone: no feature keeps an I1 or I2 allow-list (D15, D18)."""
    assert not ALLOW_LIST_DIR.exists(), ALLOW_LIST_DIR


def _section_rows(text: str, heading: str) -> list[list[str]]:
    """Return the cells of each data row under the ``## `` heading ``heading``; header and separator rows are skipped."""
    rows: list[list[str]] = []
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = line == heading
        elif in_section and line.startswith("| `"):
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def _legacy_paths(inventory_text: str) -> set[str]:
    """Return every legacy path in the Z1 table; one cell may join two paths with ``and``."""
    paths: set[str] = set()
    for row in _section_rows(inventory_text, LEGACY_SECTION):
        paths.update(part.strip().strip("`") for part in row[1].split(" and "))
    return paths


def _cites(doc: Path, legacy: str) -> bool:
    """Return True when ``doc`` names ``legacy`` as a whole path, not as the start of a longer new path."""
    return re.search(re.escape(legacy) + r"(?![\w/-]|\.\w)", doc.read_text(encoding="utf8")) is not None


def test_live_docs_cite_no_legacy_feature_path() -> None:
    """No live doc in D11 cites a legacy path that the inventory's Z1 table lists (D11, D15)."""
    legacy = _legacy_paths(INVENTORY.read_text(encoding="utf8"))
    cited = sorted((doc, path) for doc in LIVE_DOCS for path in legacy if _cites(REPO_ROOT / doc, path))

    assert not cited, cited
