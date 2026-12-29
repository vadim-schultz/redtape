"""Discovery layer operations runbook checks (chapter 22) and the translation runbook checks (azure chapter 16)."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from pathlib import Path

from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNBOOK = REPO_ROOT / "docs/operations/discovery-layer.md"
DISCOVERY_ONLINE_RUNBOOK = REPO_ROOT / "docs/operations/discovery-online.md"
SCHEDULED_JOBS = REPO_ROOT / "docs/operations/scheduled-jobs.md"
DEPLOYMENT_CHECKLIST = REPO_ROOT / "docs/operations/deployment-checklist.md"
OPERATOR_CHECKLIST = REPO_ROOT / "docs/operations/crawlers-operator-checklist.md"
POST_DEPLOY_STEPS = REPO_ROOT / "docs/operations/crawlers-post-deploy-human-steps.md"
INGEST_README = REPO_ROOT / "apps/discovery-ingest/README.md"
TRANSLATION_RUNBOOK = REPO_ROOT / "docs/operations/translation-engines.md"
RENDER_YAML = REPO_ROOT / "render.yaml"
API_ENV_EXAMPLE = REPO_ROOT / "apps/api/.env.example"
TRANSLATE_WORKFLOW = REPO_ROOT / ".github/workflows/discovery-translate.yml"
INGEST_PACKAGE = REPO_ROOT / "apps/discovery-ingest/discovery_ingest"
TRANSLATION_NAME = re.compile(r"^(AZURE_|TRANSLATION_|CLAUDE_TRANSLATE_|BUDGET_AZURE_)")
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

_MARKDOWN_LINK = re.compile(r"\]\(([^)]+)\)")


def _relative_markdown_targets(markdown: str) -> list[str]:
    targets: list[str] = []
    for raw in _MARKDOWN_LINK.findall(markdown):
        target = raw.strip()
        if not target or target.startswith("#"):
            continue
        if "://" in target:
            continue
        path_part = target.split("#", 1)[0]
        if path_part:
            targets.append(path_part)
    return targets


def test_runbook_documents_discovery_admin_emails() -> None:
    """Runbook contains DISCOVERY_ADMIN_EMAILS."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert "DISCOVERY_ADMIN_EMAILS" in text


def test_runbook_discovery_api_url_documents_host_root() -> None:
    """DISCOVERY_API_URL documents host root."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert "host root" in text
    assert "DISCOVERY_API_URL=http://localhost:8000" in text
    assert "/api/v1/discovery/machine" in text
    assert "DISCOVERY_API_URL=http://localhost:8000/api/v1/discovery/machine" not in text


def test_runbook_discovery_api_url_examples_avoid_path_doubling() -> None:
    """DISCOVERY_API_URL examples must not include the machine API path suffix."""
    text = RUNBOOK.read_text(encoding="utf-8")
    for line in text.splitlines():
        if "DISCOVERY_API_URL=" not in line:
            continue
        _, _, value = line.partition("DISCOVERY_API_URL=")
        value = value.strip().strip("`")
        if not value or value.startswith("#"):
            continue
        assert "/api/v1/discovery/machine" not in value


def test_runbook_documents_flow_route() -> None:
    """Runbook links to /admin/discovery/flow, the only discovery admin page."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert "/admin/discovery/flow" in text


def test_runbook_documents_complete_admin_route_surface_and_menu_behavior() -> None:
    """Runbook describes the flow page, its endpoint and the guarded menu links."""
    text = RUNBOOK.read_text(encoding="utf-8")
    for route in (
        "/admin/discovery",
        "/admin/discovery/flow",
        "/api/v1/discovery/admin/flow",
    ):
        assert route in text
    for menu_label in (
        "Home",
        "Browse Documents",
        "Suggest",
        "Flow",
    ):
        assert menu_label in text
    assert "allowlisted" in text.lower()
    assert "probe" in text.lower()


def test_runbook_names_no_removed_admin_route() -> None:
    """Runbook names none of the removed admin pages or endpoints."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert [path for path in REMOVED_ADMIN_PATHS if path in text] == []


def test_runbook_relative_links_resolve() -> None:
    """Relative links from runbook resolve to existing files."""
    assert RUNBOOK.is_file(), f"missing runbook: {RUNBOOK.relative_to(REPO_ROOT)}"
    text = RUNBOOK.read_text(encoding="utf-8")
    base = RUNBOOK.parent
    missing: list[str] = []
    for rel in _relative_markdown_targets(text):
        resolved = (base / rel).resolve()
        if not resolved.is_file():
            missing.append(rel)
    assert not missing, f"broken relative links in runbook: {missing}"


def test_discovery_online_runbook_mentions_platform_maintenance() -> None:
    """Discovery online runbook points at the unified platform maintenance workflow."""
    assert DISCOVERY_ONLINE_RUNBOOK.is_file()
    text = DISCOVERY_ONLINE_RUNBOOK.read_text(encoding="utf-8")
    assert "platform-maintenance" in text


def test_discovery_online_runbook_documents_scheduled_first() -> None:
    """Discovery online runbook describes GitHub Actions before laptop debugging."""
    text = DISCOVERY_ONLINE_RUNBOOK.read_text(encoding="utf-8")
    gha_pos = text.lower().find("github actions")
    laptop_pos = text.lower().find("laptop")
    assert gha_pos != -1
    assert laptop_pos != -1
    assert gha_pos < laptop_pos


def test_discovery_online_runbook_documents_idempotency_with_openplz_parity() -> None:
    """Idempotency section cross-links OpenPLZ import runbook."""
    text = DISCOVERY_ONLINE_RUNBOOK.read_text(encoding="utf-8")
    assert "Idempotency" in text or "idempotency" in text
    assert "openplz-import.md" in text


def test_federal_jurisdiction_docs_mention_de_country_query() -> None:
    """Ops canon documents resolving FEDERAL_JURISDICTION_ID from DE country row."""
    de_sql = "kind = 'COUNTRY' AND code = 'DE'"
    online = DISCOVERY_ONLINE_RUNBOOK.read_text(encoding="utf-8")
    scheduled = SCHEDULED_JOBS.read_text(encoding="utf-8")
    checklist = DEPLOYMENT_CHECKLIST.read_text(encoding="utf-8")
    assert de_sql in online
    assert "FEDERAL_JURISDICTION_ID" in online
    assert de_sql in scheduled or "kind=COUNTRY" in scheduled
    assert "FEDERAL_JURISDICTION_ID" in scheduled
    assert "print_federal_jurisdiction_id" in checklist or de_sql in checklist


_OLD_CAP_DEFAULTS = (
    "8 GiB",
    "8589934592",
    "400 MB",
    "400000000",
    "400,000",
    "4,000,000",
    "400000",
    "4000000",
    "| 480",
    "(480)",
    "default 480",
    "seconds 480",
    "| 8000",
    "| 8,000",
    "(8000)",
)
_CAP_DOCS = (
    RUNBOOK,
    DISCOVERY_ONLINE_RUNBOOK,
    SCHEDULED_JOBS,
    DEPLOYMENT_CHECKLIST,
    OPERATOR_CHECKLIST,
    POST_DEPLOY_STEPS,
    INGEST_README,
)


def _standalone(old: str) -> re.Pattern[str]:
    """Match ``old`` only when it is not part of a longer number, such as a URL id."""
    return re.compile(rf"(?<![\w,.]){re.escape(old)}(?![\w,])")


def test_the_runbooks_print_the_storage_and_database_numbers() -> None:
    """Discovery-online and the post-deploy steps agree on the object-store and database limits of the API."""
    online = DISCOVERY_ONLINE_RUNBOOK.read_text(encoding="utf-8")

    assert "9.5 GB" in online and "(475 MB)" in online
    assert "soft limit 475 MB" in POST_DEPLOY_STEPS.read_text(encoding="utf-8")


def test_no_runbook_still_prints_the_old_caps_as_defaults() -> None:
    """No operations document or README keeps 480 s, 8,000 neurons, 400 MB or 8 GiB as a default."""
    for doc in _CAP_DOCS:
        text = doc.read_text(encoding="utf-8")
        stale = [old for old in _OLD_CAP_DEFAULTS if _standalone(old).search(text)]
        assert not stale, f"{doc.name} still prints the old cap(s) {stale}"


def _ingest_aliases() -> set[str]:
    """Return the validation alias of every ingest settings field: the names of the variables the worker reads."""
    names: set[str] = set()
    for path in INGEST_PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.keyword)
                and node.arg == "validation_alias"
                and isinstance(node.value, ast.Constant)
            ):
                names.add(str(node.value.value))
    return names


def _api_translation_fields() -> set[str]:
    """Return the API setting names about translation or Azure, spelled as the environment spells them."""
    return {name.upper() for name in Settings.model_fields if "translat" in name or "azure" in name}


def _workflow_names() -> set[str]:
    """Return the GitHub variables and secrets that the translate workflow reads."""
    return set(re.findall(r"\b(?:vars|secrets)\.([A-Z][A-Z0-9_]+)", TRANSLATE_WORKFLOW.read_text(encoding="utf-8")))


def _translate_llm_model_expressions() -> list[str]:
    """Return the text after ``LLM_MODEL:`` on each line of the translate workflow."""
    return re.findall(r"^\s*LLM_MODEL:\s*(.+?)\s*$", TRANSLATE_WORKFLOW.read_text(encoding="utf-8"), re.MULTILINE)


def _translation_variables() -> set[str]:
    """Return every translation environment variable that the settings and the translate workflow read."""
    ingest = {name for name in _ingest_aliases() if TRANSLATION_NAME.match(name)}
    return ingest | _api_translation_fields() | _workflow_names()


def _undocumented(names: Iterable[str], text: str) -> list[str]:
    """Return the names that ``text`` does not spell out as whole words, sorted."""
    return sorted(name for name in names if not re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text))


def test_the_translation_runbook_names_every_translation_variable_that_settings_read() -> None:
    """docs · the translation runbook names every translation variable that the settings and the translate workflow read."""
    text = TRANSLATION_RUNBOOK.read_text(encoding="utf-8")

    assert _undocumented(_translation_variables(), text) == []


def test_a_new_azure_variable_without_documentation_fails_the_docs_check() -> None:
    """docs · a variable added to the settings but not named in the runbook is reported by the same check."""
    text = TRANSLATION_RUNBOOK.read_text(encoding="utf-8")
    added = _translation_variables() | {"AZURE_TRANSLATOR_UNDOCUMENTED"}

    assert _undocumented(added, text) == ["AZURE_TRANSLATOR_UNDOCUMENTED"]


def test_the_deployment_checklist_names_the_six_budget_resources_the_route_returns() -> None:
    """docs · the checklist says the budget route returns six resources, and names each spend resource."""
    text = DEPLOYMENT_CHECKLIST.read_text(encoding="utf-8")
    resources = sorted(
        {"r2_class_a", "r2_class_b", "browser_seconds", "neurons", "actions_minutes", "azure_translator_chars"}
    )

    assert len(resources) == 6 and "returns six resources" in text
    assert [name for name in resources if f"`{name}`" not in text] == []


def test_the_translation_runbook_covers_engines_probe_backfills_rollback_and_the_snapshot_switch() -> None:
    """docs · the runbook covers each chapter 16 topic, the provider quota answer and the only spend stop."""
    text = " ".join(TRANSLATION_RUNBOOK.read_text(encoding="utf-8").split())
    needles = (
        "TRANSLATION_ENGINE=llm",
        "translate probe --engine azure-translator",
        "TRANSLATION_GLOSSARY_MODE",
        "backfill_translations.py",
        "backfill_snapshot_translations.py",
        "SNAPSHOT_TRANSLATE_SCHEDULE",
        "enable_locale.py",
        "O5",
        "403001",
        "Provider quotas and billing alerts are the only spend stop",
    )

    assert [needle for needle in needles if needle not in text] == []


def test_the_translation_runbook_relative_links_resolve() -> None:
    """docs · relative links in the translation runbook resolve to files."""
    text = TRANSLATION_RUNBOOK.read_text(encoding="utf-8")
    missing = [
        rel for rel in _relative_markdown_targets(text) if not (TRANSLATION_RUNBOOK.parent / rel).resolve().is_file()
    ]

    assert missing == []


def test_translate_workflow_reads_its_own_model_variable() -> None:
    """docs · each translate job reads TRANSLATION_LLM_MODEL first, with DISCOVERY_LLM_MODEL as the fallback."""
    expressions = _translate_llm_model_expressions()

    assert len(expressions) == 2
    for expression in expressions:
        assert expression.startswith("${{ vars.TRANSLATION_LLM_MODEL")
        assert "|| vars.DISCOVERY_LLM_MODEL" in expression


def test_translate_workflow_never_hardcodes_a_model_without_the_fallback() -> None:
    """docs · no translate job takes its model from a literal, or skips TRANSLATION_LLM_MODEL."""
    expressions = _translate_llm_model_expressions()

    assert len(expressions) == 2
    for expression in expressions:
        assert "vars." in expression
        assert not expression.startswith("${{ vars.DISCOVERY_LLM_MODEL")
