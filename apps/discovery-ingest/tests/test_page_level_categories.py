"""Page-level categories: a procedure page keeps its codes even when no document is grounded from it."""

from __future__ import annotations

from typing import Any

import pytest
from discovery_ingest.budget import BudgetGuard
from discovery_ingest.extract.llm.ground import ground
from discovery_ingest.extract.llm.meter import NeuronMeter
from discovery_ingest.extract.llm.schema import PageExtraction
from discovery_ingest.schemas import ClaimedTask
from discovery_ingest.worker.llm_extract import LlmExtractHandler

from extract_fakes import ARTIFACT_ID
from llm_fakes import page, taxonomy
from llm_worker_fakes import RUN_NEURONS, LlmApi, ScriptedLlm, answer, llm_task, resources
from render_fakes import CATALOGUE_ID, robots_fetcher

TEXT = (
    "Bitte bringen Sie Ihren Personalausweis und die Meldebescheinigung zum Termin mit. "
    "Die Anmeldung erfolgt online oder im Bürgerbüro."
)
CODES = [{"code": "moving-house", "confidence": 0.9}, {"code": "birth-and-parenthood", "confidence": 0.9}]
DOCUMENT: dict[str, Any] = {"name": "Personalausweis", "role": "required", "quote": "Personalausweis"}


def _extraction(page_kind: str, documents: list[dict[str, Any]] | None = None) -> PageExtraction:
    payload = {
        "page_kind": page_kind,
        "category_codes": CODES,
        "documents": documents or [],
        "dependencies": [],
    }
    return PageExtraction.model_validate(payload)


def test_page_without_documents_keeps_its_categories() -> None:
    """Loop 1 happy · a service page with codes and no surviving document keeps the codes for its procedure."""
    grounded = ground(_extraction("service"), page(TEXT), taxonomy())

    assert grounded.documents == ()
    assert grounded.page_category_codes == ("moving-house", "birth-and-parenthood")
    assert grounded.category_codes == ()


@pytest.mark.parametrize(
    ("kind", "documents"),
    [("list", []), ("list", [DOCUMENT]), ("login_or_error", [DOCUMENT]), ("other", [DOCUMENT])],
)
def test_non_procedure_page_kind_carries_no_codes(kind: str, documents: list[dict[str, Any]]) -> None:
    """Loop 1 negative · a list, a login or an other page keeps no codes, with or without a grounded document."""
    grounded = ground(_extraction(kind, documents), page(TEXT), taxonomy())

    assert (grounded.page_category_codes, grounded.category_codes) == ((), ())


def _run_page(monkeypatch: pytest.MonkeyPatch, api: LlmApi, llm: ScriptedLlm) -> str:
    """Run one ``llm_extract`` task against ``api`` and return its settled outcome."""
    client = api.client(monkeypatch)
    meter = NeuronMeter(BudgetGuard(client.budget), RUN_NEURONS)
    handler = LlmExtractHandler(resources(llm), meter)
    task = ClaimedTask.model_validate(api.batches[0][0])
    return handler(task, client=client, fetcher=robots_fetcher())


def test_a_procedure_page_without_documents_posts_its_codes_before_it_completes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Loop 1 happy · the page's codes post for its procedure and artifact, then the page completes as no_documents."""
    api = LlmApi([llm_task()])

    outcome = _run_page(monkeypatch, api, ScriptedLlm(answer(page_kind="service")))

    assert outcome == "completed"
    assert api.posts == []
    ((item,),) = api.procedure_posts
    assert item["category_codes"] == ["moving-house"]
    assert (item["catalogue_service_id"], item["artifact_id"]) == (str(CATALOGUE_ID), str(ARTIFACT_ID))
    ((_task, body),) = api.named("complete")
    assert body["note"] == "no_documents"


def test_a_login_page_posts_an_empty_code_list_so_earlier_codes_are_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Loop 1 negative · a login page posts an empty code list, so codes an earlier extraction stored are cleared."""
    api = LlmApi([llm_task()])

    _run_page(monkeypatch, api, ScriptedLlm(answer(page_kind="login_or_error")))

    ((item,),) = api.procedure_posts
    assert item["category_codes"] == []
    ((_task, body),) = api.named("complete")
    assert body["note"] == "login_wall"
