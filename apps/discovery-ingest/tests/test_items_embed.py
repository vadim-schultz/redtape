"""``items embed``: each due registry item text is embedded and its vector posted; without credentials it stops before any request (D4b, step 2)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from discovery_ingest.cli import main

from embed_fakes import EmbedApi
from embedding_transport import TOKEN, embedding_success, vectors
from llm_transport import ACCOUNT_ID

DIMENSION = 1024
MODEL = "@cf/qwen/qwen3-embedding-0.6b"
FIRST, SECOND, THIRD = (str(uuid.UUID(int=number)) for number in (1, 2, 3))


class ItemsEmbedApi(EmbedApi):
    """The registry routes that ``items embed`` calls: the due pages in order, and every PUT body; no other route."""

    def __init__(self, pages: list[dict[str, Any] | int]) -> None:
        """Serve ``pages`` as the due list, in order; an ``int`` entry answers that status, and each request is recorded."""
        super().__init__([])
        self.pages = list(pages)
        self.requests: list[httpx.Request] = []
        self.puts: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Serve the next due page or status, or store a PUT as stored."""
        self.requests.append(request)
        if request.url.path.endswith("/items/embeddings/due"):
            return _due_response(self.pages.pop(0))
        body = json.loads(request.content)
        self.puts.append(body)
        stored = [
            {"document_id": row["document_id"], "locale": row["locale"], "outcome": "stored"} for row in body["vectors"]
        ]
        return httpx.Response(200, json={"items": stored})


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Run in an empty directory with the machine and Workers AI variables set."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISCOVERY_API_URL", "https://redtape.test")
    monkeypatch.setenv("DISCOVERY_API_KEY", "test-machine-key")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT_ID)
    monkeypatch.setenv("CLOUDFLARE_AI_API_TOKEN", TOKEN)


def _due(document_id: str, text: str) -> dict[str, str]:
    """Return one due item: its German text and the hash the text was built from."""
    return {"document_id": document_id, "locale": "de", "text": text, "text_hash": f"hash-{document_id}"}


def _install(monkeypatch: pytest.MonkeyPatch, api: ItemsEmbedApi, ai_requests: list[httpx.Request]) -> None:
    """Serve the machine routes from ``api`` and Workers AI with one vector of width 1024 per text."""

    def cloudflare(request: httpx.Request) -> httpx.Response:
        ai_requests.append(request)
        count = len(json.loads(request.content)["text"])
        return embedding_success(vectors(count, DIMENSION), {"prompt_tokens": 10, "neurons": 0.1})

    api.install(monkeypatch, cloudflare)


def test_embed_posts_a_vector_for_each_due_item(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Happy path: each due text is embedded in order, and one PUT stores its vector under the configured model."""
    page = {"items": [_due(FIRST, "Personalausweis"), _due(SECOND, "Reisepass"), _due(THIRD, "Geburtsurkunde")]}
    api = ItemsEmbedApi([{**page, "next_cursor": None}])
    ai_requests: list[httpx.Request] = []
    _install(monkeypatch, api, ai_requests)

    code = main(["items", "embed"])

    assert code == 0
    embedded = [text for request in ai_requests for text in json.loads(request.content)["text"]]
    assert embedded == ["Personalausweis", "Reisepass", "Geburtsurkunde"]
    assert len(api.puts) == 1 and api.puts[0]["model"] == MODEL
    posted = [(row["document_id"], row["text_hash"], len(row["embedding"])) for row in api.puts[0]["vectors"]]
    assert posted == [
        (FIRST, f"hash-{FIRST}", DIMENSION),
        (SECOND, f"hash-{SECOND}", DIMENSION),
        (THIRD, f"hash-{THIRD}", DIMENSION),
    ]
    report = json.loads(capsys.readouterr().out)
    assert report["stored"] == 3
    assert TOKEN not in json.dumps(report) and ACCOUNT_ID not in json.dumps(report)


def test_embed_without_credentials_stops_before_a_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path: without the Workers AI token the command exits 2, names the variable, and sends no request."""
    monkeypatch.delenv("CLOUDFLARE_AI_API_TOKEN")
    api = ItemsEmbedApi([{"items": [_due(FIRST, "Personalausweis")], "next_cursor": None}])
    _install(monkeypatch, api, [])

    code = main(["items", "embed"])

    captured = capsys.readouterr()
    assert code == 2
    assert "items embed needs these environment variables: CLOUDFLARE_AI_API_TOKEN" in captured.err
    assert api.requests == []


def _due_response(entry: dict[str, Any] | int) -> httpx.Response:
    """Return the due answer for one page entry: its page as 200, or an ``int`` entry as that status."""
    if isinstance(entry, int):
        return httpx.Response(entry, json={"detail": "Stored content is temporarily unavailable"})
    return httpx.Response(200, json=entry)


def test_embed_counts_skipped_rows_and_posts_the_rest(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Happy path: a page that skipped one corrupt text reports the count, and the other texts are embedded and posted."""
    page = {
        "items": [_due(FIRST, "Personalausweis"), _due(THIRD, "Geburtsurkunde")],
        "next_cursor": None,
        "skipped_corrupt": 1,
    }
    api = ItemsEmbedApi([page])
    ai_requests: list[httpx.Request] = []
    _install(monkeypatch, api, ai_requests)

    code = main(["items", "embed"])

    assert code == 0
    embedded = [text for request in ai_requests for text in json.loads(request.content)["text"]]
    assert embedded == ["Personalausweis", "Geburtsurkunde"]
    assert [row["document_id"] for row in api.puts[0]["vectors"]] == [FIRST, THIRD]
    report = json.loads(capsys.readouterr().out)
    assert report["skipped_corrupt"] == 1
    assert report["stored"] == 2


def test_embed_stops_on_a_503_and_posts_nothing_more(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative path: a 503 from the due route on a later page stops the run with exit 1, and no PUT follows it."""
    first_page = {"items": [_due(FIRST, "Personalausweis")], "next_cursor": FIRST}
    api = ItemsEmbedApi([first_page, 503])
    _install(monkeypatch, api, [])

    code = main(["items", "embed"])

    captured = capsys.readouterr()
    assert code == 1
    assert "items command failed" in captured.err
    assert len(api.puts) == 1
    assert api.requests[-1].url.path.endswith("/items/embeddings/due")
