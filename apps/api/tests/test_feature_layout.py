"""Layout guards for the feature folders: root flatness and dependency direction (C1)."""

from __future__ import annotations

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
INVENTORY = Path(__file__).resolve().parents[3] / ".plans" / "features-layering" / "inventory.md"


def _read_allow_list(feature: str) -> set[LayoutViolation]:
    """Return the (module, rule) pairs that ``feature``'s allow-list file holds; the owner column is not checked."""
    entries: set[LayoutViolation] = set()
    for line in (ALLOW_LIST_DIR / f"{feature}.txt").read_text(encoding="utf8").splitlines():
        if line.strip():
            module, rule, _owner = line.split()
            entries.add(LayoutViolation(module, rule))
    return entries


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
    """Every current I1 or I2 violation of a feature appears in its allow-list."""
    unlisted = set(layout_violations(FEATURES_ROOT, feature)) - _read_allow_list(feature)

    assert not unlisted, sorted(unlisted)


@pytest.mark.parametrize("feature", feature_names(FEATURES_ROOT))
def test_no_stale_layout_allow_list_entries(feature: str) -> None:
    """Every allow-list entry of a feature still matches a current violation."""
    stale = _read_allow_list(feature) - set(layout_violations(FEATURES_ROOT, feature))

    assert not stale, sorted(stale)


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
