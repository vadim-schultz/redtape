"""An embedding request carries at most twenty texts, in the client, the drain and the scheduled workflow (discovery stabilisation C2)."""

from __future__ import annotations

from pathlib import Path

import pytest
from discovery_ingest.extract.embedding.client import EMBED_BATCH_LIMIT
from discovery_ingest.operations.embed_drain import EmbedOptions

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "discovery-embed.yml"


def test_the_embed_batch_limit_is_twenty() -> None:
    """embed batch · the client caps one request at twenty texts."""
    assert EMBED_BATCH_LIMIT == 20


def test_the_default_embed_drain_claims_twenty_tasks() -> None:
    """embed drain · a default run claims twenty tasks, so it sends twenty texts."""
    assert EmbedOptions().max_tasks == 20


def test_the_scheduled_embed_workflow_defaults_to_twenty() -> None:
    """embed workflow · a run without a max_tasks input claims twenty tasks, not fifty."""
    assert "MAX_TASKS: ${{ inputs.max_tasks || '20' }}" in WORKFLOW.read_text(encoding="utf-8")


def test_the_embed_drain_refuses_a_claim_of_twenty_one() -> None:
    """embed drain · a max_tasks of 21 is refused before any claim; the message names the limit of 20."""
    with pytest.raises(ValueError, match="20"):
        EmbedOptions(max_tasks=21).policy()
