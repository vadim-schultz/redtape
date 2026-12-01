"""The extract_page stage is retired: no default kind, no claimable kind, no pipeline phase (discovery stabilisation C1)."""

import pytest
import typer
from discovery_ingest.cli.options import task_kinds
from discovery_ingest.operations.pipeline.stages import PHASE_TWO
from discovery_ingest.schemas import WORKER_DEFAULT_TASK_KINDS


def test_default_worker_kinds_exclude_extract_page() -> None:
    """worker kinds · the default claim kinds hold no extract_page."""
    assert "extract_page" not in WORKER_DEFAULT_TASK_KINDS


def test_task_kinds_refuses_extract_page() -> None:
    """worker kinds · an explicit --kinds value that names extract_page is a usage error."""
    with pytest.raises(typer.BadParameter):
        task_kinds("extract_page")


def test_pipeline_phase_two_runs_no_extract_page_drain() -> None:
    """pipeline · phase two holds no extract_page stage."""
    assert "extract_page" not in PHASE_TWO
