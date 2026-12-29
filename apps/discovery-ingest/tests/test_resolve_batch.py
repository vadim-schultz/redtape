"""resolve batch: claim a packet, ask the model, post the verdict; an answer that is no usable reply posts abstain."""

from __future__ import annotations

import json

from discovery_ingest.extract.llm.errors import LlmInvalidOutput, LlmQuotaExceeded, LlmRequestError
from discovery_ingest.worker.resolve_batch import BatchResult, ResolveContext, run_resolve_batch
from discovery_ingest.worker.tally import Tally

from resolve_fakes import ResolveApi, ScriptedModel, batch_context, document_id, packet, reply, task_uuid


def _context(api: ResolveApi, llm: ScriptedModel) -> ResolveContext:
    """A batch context with the default claim size."""
    return batch_context(api, llm)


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


def test_unknown_document_id_in_reply_posts_abstain() -> None:
    """resolve batch · a reply that names a document outside the packet posts abstain, never an accept."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(reply(9))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "abstain"}}]}]
    assert (tally.completed, tally.failed) == (1, 0)


def test_model_invalid_output_posts_abstain() -> None:
    """resolve batch · an answer the adapter cannot read posts abstain."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(LlmInvalidOutput("the model answer is not valid JSON"))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "abstain"}}]}]
    assert (tally.completed, tally.failed) == (1, 0)


def test_none_reply_posts_new_verdict() -> None:
    """resolve batch · a reply of none posts new, so the candidate starts a document of its own."""
    api = ResolveApi([packet(0, [0, 1])])
    llm = ScriptedModel(json.dumps({"document_id": "none"}))

    _result, tally = _run(_context(api, llm))

    assert api.bodies["complete"] == [{"items": [{"task_id": str(task_uuid(0)), "verdict": {"verdict": "new"}}]}]
    assert tally.completed == 1


def test_the_neurons_of_every_answered_call_are_written_into_the_tally() -> None:
    """resolve batch · two answered packets count two calls and the neurons both reported."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(reply(1), neurons=5.0))

    _result, tally = _run(ctx)
    ctx.adjudicator.settle_tally(tally)

    assert (tally.llm_calls, tally.neurons_used) == (2, 10.0)


def test_quota_refusal_stops_the_drain_and_posts_nothing() -> None:
    """resolve batch · a provider quota error posts nothing and stops with llm_quota."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(LlmQuotaExceeded("daily neurons used up")))

    result, _tally = _run(ctx)

    assert result.stop is not None and result.stop.reason == "llm_quota"
    assert api.bodies["complete"] == []


def test_retryable_request_error_leaves_its_packet_unposted() -> None:
    """resolve batch · a failed request gets its packet no verdict; the batch goes on with the next one."""
    api = ResolveApi([packet(0, [0, 1]), packet(1, [0, 1])])
    ctx = batch_context(api, ScriptedModel(LlmRequestError("Cloudflare HTTP 503", retryable=True), reply(1)))

    result, tally = _run(ctx)

    assert result.stop is None and result.size == 2
    assert [item["task_id"] for item in api.bodies["complete"][0]["items"]] == [str(task_uuid(1))]
    assert (tally.completed, tally.failed) == (1, 1)
    assert api.bodies["fail"] == [] and api.bodies["release"] == []
