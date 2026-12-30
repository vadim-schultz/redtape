"""Extraction documentation contracts (chapter E9): what the operations docs must say about the shipped suite."""

from __future__ import annotations

import re

import pytest
from app.config import Settings
from tests.crawlers_docs_support import other_cloudflare_settings, unqualified_lines
from tests.extraction_docs_support import (
    CHECKLIST,
    DEPLOYMENT_CHECKLIST,
    DISCOVERY_LAYER,
    DISCOVERY_ONLINE,
    EXTRACTION_DOCS,
    INGEST,
    INGEST_README,
    LOOP_DOC,
    OPS,
    REPO_ROOT,
    SCHEDULED_JOBS,
    WORKFLOWS,
    missing,
    read,
    squashed,
)

_NEGATION = ("not ", "no ", "never", "out of scope", "later", "future", "separate", "without", "nothing", "stays")
# Document translation left this list when the search-first suite shipped it (chapters 13 to 15).
_OUT_OF_SCOPE_TOPICS = (
    "per-document tag",
    "edge emit",
    "emit edges",
    "automatic emit",
    "emits automatically",
)
_SPEND_STOP = "Provider quotas and billing alerts are the only spend stop"
_REMOVED_TERMS = (
    "--neuron-budget",
    "--browser-budget-seconds",
    "--max-neurons",
    "--max-browser-seconds",
    "--max-usage",
    "--govdata-max-pages",
    "--pvog-max-pages",
    "budget show",
    "report-minutes",
    "neuron_budget",
    "GOVDATA_MAX_PAGES",
    "PVOG_MAX_PAGES",
    "QUERY_EMBED_RESERVE",
    "AZURE_DOCUMENT_BUDGET_SHARE",
    "AZURE_DAILY_CHAR_PACE",
    "AZURE_WINDOW_ANCHOR",
    "AZURE_TRANSLATOR_MIN_REMAINING_CHARS",
)


def test_extraction_docs_mention_the_llm_extract_kind_the_provider_quota_and_release_on_limit() -> None:
    """The drain runbook explains the kind, the neuron count, the stop reasons and the release rule."""
    assert not missing(DISCOVERY_ONLINE, ("`llm_extract`", "neuron", "`llm_quota`", "4006"))
    assert not missing(DISCOVERY_ONLINE, ("`db_limit`, `llm_budget` and `browser_budget` are no longer reported",))
    assert not missing(DISCOVERY_ONLINE, ("Limits release, pages fail", "release the in-flight", "`no_content`"))
    assert not missing(DISCOVERY_ONLINE, ("`no_documents`", "`login_wall`", "usage.neurons"))
    assert not missing(SCHEDULED_JOBS, ("discovery-llm.yml", "discovery-llm-probe.yml", "DISCOVERY_LLM_SCHEDULE"))


def test_the_drain_runbook_states_the_only_spend_stop_and_the_dedupe_identity() -> None:
    """Provider quotas stop a run; a re-render queues no second task."""
    for doc in (DISCOVERY_ONLINE, SCHEDULED_JOBS, CHECKLIST, INGEST_README):
        assert not missing(doc, (_SPEND_STOP,)), doc.name
    assert not missing(DISCOVERY_ONLINE, ("10,000", "catalogue row, the kind, the target URL"))
    assert not missing(DISCOVERY_ONLINE, ("never queues a second task",))


def test_the_worker_docs_name_no_removed_flag_or_budget_command() -> None:
    """No worker document tells the operator to pass a removed flag, set a removed variable or run a budget command."""
    documents = [INGEST_README, INGEST / ".env.example", *sorted(OPS.glob("*.md"))]
    assert [(path.name, term) for path in documents for term in _REMOVED_TERMS if term in read(path)] == []


def test_the_workflow_docs_match_the_llm_workflow_inputs_and_the_render_default() -> None:
    """The model input has the code default, and the render workflow's default-on LLM_ENQUEUE is documented."""
    workflow = read(WORKFLOWS / "discovery-llm.yml")
    model = re.search(
        r'^DEFAULT_LLM_MODEL = "(@cf/[^"]+)"',
        read(REPO_ROOT / "apps/discovery-ingest/discovery_ingest/llm_settings.py"),
        re.M,
    )
    assert model and f'default: "{model.group(1)}"' in workflow and "required: true" not in workflow
    assert "DISCOVERY_LLM_SCHEDULE == 'enabled'" in workflow
    assert "vars.DISCOVERY_LLM_MODEL" in workflow
    assert not missing(SCHEDULED_JOBS, ("`llm_model`", "`DISCOVERY_LLM_MODEL`", model.group(1)))
    assert "LLM_ENQUEUE" in read(WORKFLOWS / "discovery-render.yml")
    assert not missing(CHECKLIST, ("LLM_ENQUEUE", "discovery-render.yml", "`env`"))
    assert not missing(SCHEDULED_JOBS, ("`LLM_ENQUEUE:", "discovery-render.yml"))


def test_extraction_docs_state_that_nothing_is_emitted_automatically_and_that_edges_are_staged_not_emitted() -> None:
    """Invariant 4: staging only; edge emit does not exist."""
    assert not missing(DISCOVERY_LAYER, ("Edges are staged, not emitted", "emits nothing"))
    assert not missing(LOOP_DOC, ("Nothing is emitted automatically", "edge emit does not exist"))
    assert "Edge emit" in read(LOOP_DOC).split("## Out of scope", 1)[1]


def test_the_operator_docs_state_the_paid_workers_plan() -> None:
    """Happy path (N2 loop G): the token stays out of Render, and the checklist and OP3 name the paid Workers plan."""
    checklist = squashed(DEPLOYMENT_CHECKLIST)
    assert "CLOUDFLARE_AI_API_TOKEN" in checklist and "**not a Render variable**" in checklist
    assert "the account is on the Workers **Paid** plan" in checklist
    assert "CLOUDFLARE" not in read(REPO_ROOT / "render.yaml")
    assert not other_cloudflare_settings()
    assert not missing(CHECKLIST, ("Confirm the Workers Paid plan", "OP3"))


def test_no_operator_document_requires_the_free_workers_plan() -> None:
    """Negative path (N2 loop G): no operator document requires the free Workers plan or forbids Workers Paid."""
    banned = ("Workers Free", "Workers **Free**", "no Workers Paid", "Do not upgrade to Workers Paid")
    hits = [(path.name, term) for path in sorted(OPS.glob("*.md")) for term in banned if term in read(path)]

    assert hits == []


def test_extraction_docs_describe_the_grounding_rule_and_the_tag_confidence_floor_with_the_real_constant() -> None:
    """The inclusion floor named in the runbook matches tags.py's own constant (situation-tag-hierarchy chapter 1)."""
    from app.features.discovery.domain.tags import MIN_SUGGESTED_SCORE

    assert not missing(DISCOVERY_LAYER, ("Grounding rule", "Tag confidence score", "tag codes"))
    assert not missing(DISCOVERY_LAYER, ("`MIN_SUGGESTED_SCORE`", "noisy-OR"))
    assert MIN_SUGGESTED_SCORE == 0.05
    assert not missing(DISCOVERY_LAYER, ("(0.05)",))
    assert "discovery_tag_min" not in " ".join(Settings.model_fields)


@pytest.mark.parametrize("path", EXTRACTION_DOCS, ids=lambda path: path.name)
def test_docs_do_not_claim_per_document_tags_edge_emit_or_automatic_emit_as_shipped(path) -> None:
    """Negative scope contract: every line about an out-of-scope topic says it is not built."""
    claims = unqualified_lines(path, _OUT_OF_SCOPE_TOPICS, _NEGATION)
    assert not claims, f"{path.name} presents out-of-scope work as shipped: {claims}"


def test_the_scope_check_flags_a_claim_without_a_negation_and_accepts_a_negated_one(tmp_path) -> None:
    """Pair for the scope contract: the detector fires on a positive claim and stays quiet on a denial."""
    page = tmp_path / "page.md"
    page.write_text(
        "The suite ships edge emit.\nEdge emit is out of scope.\nThe suite emits automatically.\n", encoding="utf-8"
    )
    claims = unqualified_lines(page, _OUT_OF_SCOPE_TOPICS, _NEGATION)
    assert claims == ["The suite ships edge emit.", "The suite emits automatically."]
