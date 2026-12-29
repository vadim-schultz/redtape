"""The render job passes RENDER_FUSED_SCREENSHOT, default off (chapter 16, D16)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from discovery_ingest.config import load_browser_settings

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
RENDER = "discovery-render.yml"
FLAG = "RENDER_FUSED_SCREENSHOT"


def _document(name: str) -> dict[Any, Any]:
    """Return the parsed workflow ``name``."""
    document = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return document


def test_the_render_job_passes_render_fused_screenshot_from_its_variable_defaulting_to_false() -> None:
    """render workflow · the job env carries RENDER_FUSED_SCREENSHOT from the repository variable, default 'false'."""
    env = _document(RENDER)["jobs"]["drain"]["env"]

    assert env[FLAG] == "${{ vars.RENDER_FUSED_SCREENSHOT || 'false' }}"


def test_the_render_job_never_enables_the_fused_path_when_the_variable_is_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """render workflow · an unset variable resolves to the 'false' default, and the config reads it as off."""
    expression = _document(RENDER)["jobs"]["drain"]["env"][FLAG]
    default = re.fullmatch(r"\$\{\{ vars\.RENDER_FUSED_SCREENSHOT \|\| '([^']*)' \}\}", expression)

    assert default is not None and default.group(1) == "false"
    monkeypatch.setenv(FLAG, default.group(1))
    assert load_browser_settings().render_fused_screenshot is False
