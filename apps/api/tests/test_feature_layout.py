"""Layout guards for the feature folders: root flatness and dependency direction (C1)."""

from __future__ import annotations

from pathlib import Path

from layout_ast import LayoutViolation, layout_violations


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
