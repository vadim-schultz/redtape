"""resolve batch: claim a packet, ask the model, post the verdict; an answer that is no usable reply posts abstain."""

from __future__ import annotations

import json

from discovery_ingest.budget import BudgetGuard
from discovery_ingest.extract.llm.errors import LlmInvalidOutput
from discovery_ingest.extract.llm.meter import open_neuron_meter
from discovery_ingest.resolution.adjudicate import ModelAdjudicator
from discovery_ingest.worker.resolve_batch import BatchResult, ResolveContext, run_resolve_batch
from discovery_ingest.worker.tally import Tally

from resolve_fakes import MODEL, ResolveApi, ScriptedModel, document_id, packet, reply, task_uuid


def _context(api: ResolveApi, llm: ScriptedModel, *, max_tasks: int = 20) -> ResolveContext:
    """A batch context whose verdicts come from ``llm`` under a generous neuron run budget."""
    machine = api.machine()
    meter = open_neuron_meter(1000.0, BudgetGuard(machine.budget))
    assert meter is not None
    return ResolveContext(
        api=machine.resolution,
        adjudicator=ModelAdjudicator(llm=llm, meter=meter, model=MODEL),
        max_tasks=max_tasks,
    )


def _run(ctx: ResolveContext) -> tuple[BatchResult, Tally]:
    """Run one batch and return its result with the tally it filled."""
    tally = Tally()
    return run_resolve_batch(ctx, tally), tally


def test_batch_claims_packet_prompts_and_posts_accept_verdict() -> None:
    """resolve batch · claims one packet, prompts the model with its title, and posts accept for the chosen document."""
    api = ResolveApi([packet(0, [0, 1], title="Führungszeugnis")])
    llm = ScriptedModel(reply(1))

    result, tally = _run(_context(api, llm))

    assert (result.size, result.stop) == (1, None)
    assert api.bodies["claim"] == [{"limit": 20}]
    [request] = llm.requests
    assert "Führungszeugnis" in request.messages[-1]["content"]
    assert api.bodies["complete"] == [
        {
            "items": [
                {
                    "task_id": str(task_uuid(0)),
                    "verdict": {"verdict": "accept", "document_id": str(document_id(1))},
                }
            ]
        }
    ]
    assert (tally.claimed, tally.completed, tally.failed, tally.llm_calls) == (1, 1, 0, 1)


def test_invalid_json_posts_abstain_and_changes_nothing() -> None:
    """resolve batch · an answer that is not JSON posts abstain; no fail, no release and no second verdict."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel("Sure, the first document fits.")

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "abstain"}}]}]
    assert api.bodies["fail"] == [] and api.bodies["release"] == []
    assert (tally.completed, tally.failed) == (1, 0)
    assert api.ledger.writes_to("neurons") == ["reserve", "adjust"]


def test_unknown_document_id_in_reply_posts_abstain() -> None:
    """resolve batch · a reply that names a document outside the packet posts abstain, never an accept."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(reply(9))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "abstain"}}]}]
    assert (tally.completed, tally.failed) == (1, 0)


def test_model_invalid_output_posts_abstain_and_keeps_the_reservation() -> None:
    """resolve batch · an answer the adapter cannot read posts abstain; the reservation stays, since the call was billed."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(LlmInvalidOutput("the model answer is not valid JSON"))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "abstain"}}]}]
    assert api.ledger.writes_to("neurons") == ["reserve"]
    assert (tally.completed, tally.failed) == (1, 0)


def test_none_reply_posts_new_verdict() -> None:
    """resolve batch · a reply of none posts new, so the candidate starts a document of its own."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(json.dumps({"document_id": "none"}))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "new"}}]}]
    assert tally.completed == 1
