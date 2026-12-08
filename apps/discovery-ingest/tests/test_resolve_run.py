"""resolve run: with RESOLVE_LLM_MODEL unset every packet gets abstain; a model without credentials stops before any claim."""

from __future__ import annotations

import pytest
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.run import ResolveEnv, ResolveOptions, run_resolve
from discovery_ingest.worker.llm_setup import EXIT_MISSING_SETTINGS, LlmSetupError

from llm_transport import settings
from resolve_fakes import MODEL, ResolveApi, packet


def test_unset_model_posts_abstain_for_every_packet() -> None:
    """resolve run · with no model set, each leased packet is posted as abstain, and no budget or model call happens."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0])])

    env = ResolveEnv(machine=api.machine(), llm=settings(), model=None)

    report = run_resolve(ResolveOptions(max_tasks=20, max_batches=1), env)

    verdicts = [item["verdict"] for body in api.bodies["complete"] for item in body["items"]]
    assert verdicts == [{"verdict": "abstain"}, {"verdict": "abstain"}]
    assert api.ledger.calls == []
    assert (report.claimed, report.completed, report.stop_reason) == (2, 2, "batch_limit")


def test_model_without_credentials_stops_before_any_claim() -> None:
    """resolve run · a model with no Workers AI credentials refuses the drain before it leases a packet."""
    api = ResolveApi([packet(0, [0, 1])])
    without_credentials = LlmSettings.model_validate({})

    with pytest.raises(LlmSetupError, match="CLOUDFLARE_AI_API_TOKEN") as refused:
        run_resolve(ResolveOptions(), ResolveEnv(machine=api.machine(), llm=without_credentials, model=MODEL))

    assert refused.value.exit_code == EXIT_MISSING_SETTINGS
    assert api.bodies["claim"] == []
