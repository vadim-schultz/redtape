"""DrainPolicy knows which kinds need browser time and asks no budget for them (chapter 15, Loop C)."""

from __future__ import annotations

import pytest
from discovery_ingest.schemas import BROWSER_TASK_KINDS, WORKER_DEFAULT_TASK_KINDS
from discovery_ingest.worker.policy import DrainPolicy


def test_default_kinds_exclude_render_page_and_capture_screenshot() -> None:
    """policy · the default worker kinds never include a browser kind."""
    assert set(BROWSER_TASK_KINDS) == {"render_page", "capture_screenshot"}
    assert not set(WORKER_DEFAULT_TASK_KINDS) & set(BROWSER_TASK_KINDS)
    assert DrainPolicy().drains_browser_kinds is False


def test_a_browser_kind_needs_no_browser_budget() -> None:
    """policy · render_page or capture_screenshot drain with no browser-time bound; the other bounds still apply."""
    for kinds in (("render_page",), ("fetch_url", "capture_screenshot")):
        assert DrainPolicy(kinds=kinds).drains_browser_kinds is True

    with pytest.raises(ValueError, match="max_batches"):
        DrainPolicy(kinds=("render_page",), max_batches=0)
