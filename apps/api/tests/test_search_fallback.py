"""Every embedder problem degrades to keyword-only search with a 200, never to an error (chapter 8)."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest
from app.features.search.adapters.cloudflare_embedder import CloudflareQueryEmbedder
from app.features.search.domain.query_embedder import QueryEmbedder, UnavailableQueryEmbedder
from sqlalchemy.orm import Session

from query_embedder_support import ACCOUNT, TOKEN, FakeQueryEmbedder, ScriptedWorkersAi
from search_api_fixtures import URL, serve_with
from search_query_world import indexed, query_vector


def timing_out() -> QueryEmbedder:
    def respond(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    return CloudflareQueryEmbedder(ACCOUNT, TOKEN, "m", dim=3, timeout_s=0.1, http=ScriptedWorkersAi(respond).client())


def erroring() -> QueryEmbedder:
    http = ScriptedWorkersAi(lambda _request: httpx.Response(500, text="boom")).client()
    return CloudflareQueryEmbedder(ACCOUNT, TOKEN, "m", dim=3, timeout_s=0.1, http=http)


def working() -> QueryEmbedder:
    return FakeQueryEmbedder({"kindergeld": query_vector()})


PROBLEMS: dict[str, Callable[[], QueryEmbedder]] = {
    "timeout": timing_out,
    "error": erroring,
    "missing-token": UnavailableQueryEmbedder,
    "embedder-returns-none": FakeQueryEmbedder,
}


@pytest.mark.parametrize("problem", PROBLEMS)
def test_an_embedder_problem_returns_200_with_keyword_search(
    problem: str, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    indexed(db_session, "Kindergeld Antrag")
    indexed(db_session, "Semantic only", similarity=0.9)
    embedder = PROBLEMS[problem]()

    with serve_with(monkeypatch, db_session, embedder) as client:
        response = client.get(URL, params={"q": "kindergeld"})

    body = response.json()
    assert response.status_code == 200
    assert body["search_mode"] == "keyword"
    assert [item["title"] for item in body["items"]] == ["Kindergeld Antrag"]
    assert all(item["similarity"] is None for item in body["items"])


def test_a_working_embedder_is_hybrid(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    indexed(db_session, "Kindergeld Antrag")
    indexed(db_session, "Semantic only", similarity=0.9)

    with serve_with(monkeypatch, db_session, working()) as client:
        body = client.get(URL, params={"q": "kindergeld"}).json()

    assert body["search_mode"] == "hybrid"
    assert sorted(item["title"] for item in body["items"]) == ["Kindergeld Antrag", "Semantic only"]
