"""The totals of one items embedding run, and the two tallies that add a page and a batch to them (D4b, D4c)."""

from __future__ import annotations

from pydantic import BaseModel

from discovery_ingest.items.models import EmbeddingsPutResponse


class EmbedRunReport(BaseModel):
    """The totals of one run: the due texts, the API's answer to each vector, and the corrupt texts skipped."""

    due: int = 0
    stored: int = 0
    stale: int = 0
    rejected: int = 0
    skipped_corrupt: int = 0

    def tallied(self, due: int, response: EmbeddingsPutResponse) -> EmbedRunReport:
        """Return the report with ``due`` texts added and the outcomes of ``response`` counted."""
        outcomes = [row.outcome for row in response.items]
        return self.model_copy(
            update={
                "due": self.due + due,
                "stored": self.stored + outcomes.count("stored"),
                "stale": self.stale + outcomes.count("stale"),
                "rejected": self.rejected + outcomes.count("rejected"),
            }
        )

    def skipping(self, count: int) -> EmbedRunReport:
        """Return the report with ``count`` corrupt texts added to its skipped total."""
        return self.model_copy(update={"skipped_corrupt": self.skipped_corrupt + count})
