"""The item embedding run: each due item text is embedded in batches and its vector is posted, batch by batch (D4b)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Protocol

from pydantic import BaseModel

from discovery_ingest.extract.embedding.client import EMBED_BATCH_LIMIT, Embedder, Vector
from discovery_ingest.items.models import (
    DueEmbeddingRead,
    DueEmbeddingsPage,
    EmbeddingsPut,
    EmbeddingsPutResponse,
    EmbeddingVectorPut,
)

DUE_PAGE = 50
"""Due items per fetch; with the locales of each item, a page is still split into batches of ``EMBED_BATCH_LIMIT``."""


class EmbedRunReport(BaseModel):
    """The totals of one embedding run: the texts that were due, how the API answered their vectors, and the corrupt texts it skipped."""

    due: int = 0
    stored: int = 0
    stale: int = 0
    rejected: int = 0
    skipped_corrupt: int = 0


class EmbeddingsAPI(Protocol):
    """The two calls that the embedding run needs from the items client."""

    def embeddings_due(self, *, cursor: str | None, limit: int) -> DueEmbeddingsPage:
        """Return one page of item texts that have no vector of the configured model."""
        ...

    def put_embeddings(self, body: EmbeddingsPut) -> EmbeddingsPutResponse:
        """Store one batch of vectors and return the outcome of each."""
        ...


class ItemEmbedder:
    """Embed the due item texts with one model, and post the vectors of each batch."""

    def __init__(self, api: EmbeddingsAPI, embedder: Embedder, model: str) -> None:
        """Bind the run to the items client, the embedding client and the model that names the vectors."""
        self._api = api
        self._embedder = embedder
        self._model = model

    def run(self) -> EmbedRunReport:
        """Embed every due text from the first item to the last, and return the totals."""
        report = EmbedRunReport()
        for page in self._pages():
            report = self._page_report(report, page)
        return report

    def _pages(self) -> Iterator[DueEmbeddingsPage]:
        """Yield each page of due texts, following the cursor until a page has no next cursor."""
        cursor: str | None = None
        while True:
            page = self._api.embeddings_due(cursor=cursor, limit=DUE_PAGE)
            yield page
            if page.next_cursor is None:
                return
            cursor = page.next_cursor

    def _page_report(self, report: EmbedRunReport, page: DueEmbeddingsPage) -> EmbedRunReport:
        """Embed and post each batch of ``page``, and add its outcomes and its skipped texts to ``report``."""
        report = _skipped(report, page.skipped_corrupt)
        for batch in _batches(page.items):
            response = self._post(batch, self._embed(batch))
            report = _tallied(report, len(batch), response)
        return report

    def _embed(self, batch: Sequence[DueEmbeddingRead]) -> list[Vector]:
        """Return one vector per text of ``batch``, in order."""
        return list(self._embedder.embed([row.text for row in batch]).vectors)

    def _post(self, batch: Sequence[DueEmbeddingRead], vectors: Sequence[Vector]) -> EmbeddingsPutResponse:
        """Put the vectors of ``batch`` under the model, each with the hash of the text it was built from."""
        body = EmbeddingsPut(
            model=self._model,
            vectors=[
                EmbeddingVectorPut(
                    document_id=row.document_id, locale=row.locale, text_hash=row.text_hash, embedding=list(vector)
                )
                for row, vector in zip(batch, vectors, strict=True)
            ],
        )
        return self._api.put_embeddings(body)


def _batches(rows: Sequence[DueEmbeddingRead]) -> Iterator[Sequence[DueEmbeddingRead]]:
    """Yield ``rows`` in slices of at most ``EMBED_BATCH_LIMIT``, in order."""
    for start in range(0, len(rows), EMBED_BATCH_LIMIT):
        yield rows[start : start + EMBED_BATCH_LIMIT]


def _tallied(report: EmbedRunReport, due: int, response: EmbeddingsPutResponse) -> EmbedRunReport:
    """Return ``report`` with ``due`` texts added and the outcomes of ``response`` counted."""
    outcomes = [row.outcome for row in response.items]
    return report.model_copy(
        update={
            "due": report.due + due,
            "stored": report.stored + outcomes.count("stored"),
            "stale": report.stale + outcomes.count("stale"),
            "rejected": report.rejected + outcomes.count("rejected"),
        }
    )


def _skipped(report: EmbedRunReport, count: int) -> EmbedRunReport:
    """Return ``report`` with ``count`` corrupt texts added to its skipped total."""
    return report.model_copy(update={"skipped_corrupt": report.skipped_corrupt + count})
