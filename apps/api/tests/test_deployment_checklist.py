"""Production deployment checklist doc tests (discovery online chapter 9)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CHECKLIST = REPO_ROOT / "docs/operations/deployment-checklist.md"
PRODUCTION_SETUP = REPO_ROOT / "docs/operations/discovery-online-production-setup.md"
RUNBOOK = REPO_ROOT / "docs/operations/static-content-runbook.md"
SCHEDULED_JOBS = REPO_ROOT / "docs/operations/scheduled-jobs.md"
RENDER_YAML = REPO_ROOT / "render.yaml"
RUNBOOK_SECTIONS = (
    "## Purpose",
    "## Limits",
    "## Expand",
    "## Backfill and verify",
    "## Contract",
    "## Reclaim",
    "## Sweep",
    "## Retention",
    "## Backup",
    "## Stop conditions",
)
CREDENTIAL_PATTERN = re.compile(r"[a-z+]+://[^\s/:@]+:[^\s@/]+@|\brt_[A-Za-z0-9]{16,}")
REMOVED_ADMIN_PATHS = (
    "/admin/discovery/catalogue",
    "/admin/discovery/coverage",
    "/admin/discovery/tasks",
    "/admin/discovery/documents",
    "/admin/discovery/pipeline",
    "/api/v1/discovery/admin/tasks",
    "/api/v1/discovery/admin/coverage",
    "/api/v1/discovery/admin/catalogue",
    "/api/v1/admin/translations/coverage",
)


def test_deployment_checklist_mentions_discovery_admin_emails() -> None:
    """Checklist documents DISCOVERY_ADMIN_EMAILS for production Render."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "DISCOVERY_ADMIN_EMAILS" in text


def test_render_yaml_does_not_commit_discovery_admin_emails() -> None:
    """Discovery admin allowlist is dashboard-only, not a committed envVar value."""
    text = RENDER_YAML.read_text(encoding="utf-8")
    assert "key: DISCOVERY_ADMIN_EMAILS" not in text


def test_deployment_checklist_documents_worker_discovery_probe_sequence() -> None:
    """Checklist records health, auth, proxy, and JSON discovery checks."""
    text = CHECKLIST.read_text(encoding="utf-8")
    expected = (
        "/health",
        "same-origin",
        "/api/v1/discovery/admin/flow",
        "HTTP `401`",
        "expected response is HTTP `403`",
        "expected response is HTTP `200`",
    )
    positions = [text.index(marker) for marker in expected]
    assert positions == sorted(positions)
    assert "Authorization: Bearer" in text
    assert "valid JSON" in text


def test_production_setup_lists_flow_route() -> None:
    """Production verification includes the flow page, the only discovery admin page."""
    text = PRODUCTION_SETUP.read_text(encoding="utf-8")
    assert "/admin/discovery/flow" in text


def test_deployment_checklist_names_no_removed_endpoint() -> None:
    """Checklist names none of the removed admin pages or endpoints."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert [path for path in REMOVED_ADMIN_PATHS if path in text] == []


def _section(text: str, heading: str) -> str:
    """Return the text from ``heading`` up to the next level-2 heading."""
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def test_deployment_checklist_marks_the_500_mb_read_only_figure_open_for_the_owner() -> None:
    """Happy path: the checklist labels the 500 MB read-only figure as open for the owner."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "open for the owner" in text


def test_deployment_checklist_does_not_state_read_only_at_500_mb_as_fact() -> None:
    """Negative path: the checklist no longer states the 500 MB read-only claim as fact."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "read-only at 500 MB" not in text


def test_deployment_checklist_links_the_static_content_runbook() -> None:
    """Happy path: the checklist links the runbook, and the link target exists."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "(static-content-runbook.md)" in text
    assert RUNBOOK.is_file()


def test_deployment_checklist_verify_failure_blocks_the_contract_step() -> None:
    """Negative path: the verify command is named, and a non-zero exit blocks the contract step."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "verify_static_content" in text
    assert "exits `1`" in text
    assert "blocks the contract step" in text


def test_deployment_checklist_names_the_r2_cap_check_before_backfill() -> None:
    """Happy path: the checklist names the R2 cap check that runs before a backfill."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "R2 cap check" in text


def test_deployment_checklist_r2_cap_stop_answers_503_and_writes_nothing() -> None:
    """Negative path: a backfill that hits an R2 cap answers 503 and writes nothing."""
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "answers `503` and writes nothing" in text


def test_static_content_runbook_has_the_cutover_sections_in_order() -> None:
    """Happy path: the runbook holds each cutover section, in the order the cutover runs them."""
    text = RUNBOOK.read_text(encoding="utf-8")
    positions = [text.index(heading) for heading in RUNBOOK_SECTIONS]
    assert positions == sorted(positions)


def test_static_content_runbook_stop_conditions_name_each_failure() -> None:
    """Negative path: the stop conditions name each stop reason, the verify exit and the R2 cap."""
    stops = _section(RUNBOOK.read_text(encoding="utf-8"), "## Stop conditions")
    for marker in ("database_soft_limit", "object_store_unavailable", "exits `1`", "R2 cap"):
        assert marker in stops


def test_static_content_docs_hold_no_credentials() -> None:
    """Negative path: no connection string with a password, and no key-shaped token, appears in the docs."""
    for path in (RUNBOOK, CHECKLIST, SCHEDULED_JOBS):
        assert not CREDENTIAL_PATTERN.search(path.read_text(encoding="utf-8")), path.name


def test_scheduled_jobs_lists_the_static_content_maintenance_workflow() -> None:
    """Happy path: the scheduled-jobs page names the maintenance workflow file and its 120-minute timeout."""
    text = SCHEDULED_JOBS.read_text(encoding="utf-8")
    assert "static-content-maintenance.yml" in text
    assert "120 minutes" in text


def test_scheduled_jobs_sweep_runs_on_demand_and_deletes_nothing_by_default() -> None:
    """Negative path: the sweep runs on demand only, and its apply input is off by default."""
    section = _section(SCHEDULED_JOBS.read_text(encoding="utf-8"), "## Static content maintenance")
    assert "on demand" in section
    assert "`apply`" in section
    assert "dry run" in section
