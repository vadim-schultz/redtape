"""The pipeline plan: the stages with ready work, from queue summaries (chapter 12)."""

from __future__ import annotations

from discovery_ingest.extract.embedding.client import EMBED_BATCH_LIMIT
from discovery_ingest.operations.embed_drain import EmbedOptions
from discovery_ingest.operations.pipeline import (
    RUN_CEILING_SECONDS,
    STAGES,
    OmittedStage,
    PlanContext,
    PlanFacts,
    build_plan,
    read_plan_facts,
    stage_by_id,
)

from cli_adapters import accepts, parsed_params
from pipeline_fakes import FakeMachine


def facts(ready: dict[str, int] | None = None, *, unconfigured: frozenset[str] = frozenset()) -> PlanFacts:
    """Return plan facts with ``ready`` work per stage."""
    return PlanFacts(ready=ready or {}, unconfigured=unconfigured)


def reasons(omitted: list[OmittedStage]) -> set[tuple[str, str]]:
    """Return the ``(stage, reason)`` pairs of the omitted stages."""
    return {(item.stage, item.reason) for item in omitted}


def test_plan_omits_a_stage_with_no_ready_work() -> None:
    plan = build_plan(facts({"render": 4}))

    assert [planned.stage for planned in plan.stages] == ["render"]
    assert ("embed", "no ready work") in reasons(plan.omitted)


def test_plan_includes_a_stage_with_ready_work() -> None:
    plan = build_plan(facts({"embed": 120}))

    (embed,) = plan.stages
    assert embed.stage == "embed"
    assert embed.ready == 120


def test_plan_leaves_out_a_stage_that_is_not_configured() -> None:
    plan = build_plan(facts({"llm": 50}, unconfigured=frozenset({"llm"})))

    assert plan.stages == []
    assert ("llm", "not configured") in reasons(plan.omitted)


def test_plan_names_the_fixed_ceiling_the_run_is_held_to() -> None:
    plan = build_plan(facts({"render": 5}))

    assert plan.ceiling_seconds == RUN_CEILING_SECONDS


def _embed_options(argv: list[str]) -> EmbedOptions:
    """Return the embedding drain options that the arguments of a stage name."""
    params = parsed_params(argv)
    return EmbedOptions(
        max_tasks=params["max_tasks"],
        max_batches=params["max_batches"],
        time_budget_seconds=params["time_budget_seconds"],
        neuron_budget=params["neuron_budget"],
    )


def test_card_translation_drains_cards_with_the_llm_engine() -> None:
    argv = stage_by_id("card_translation").argv(600.0)

    assert argv[argv.index("--engine") + 1] == "llm"
    assert "--neuron-budget" not in argv


def test_no_stage_names_the_azure_engine() -> None:
    assert all("azure-translator" not in spec.flags for spec in STAGES)


def test_embed_stage_bounds_pass_the_embed_policy() -> None:
    _embed_options(stage_by_id("embed").argv(600.0)).policy()


def test_embed_stage_asks_for_no_more_texts_than_one_request_holds() -> None:
    options = _embed_options(stage_by_id("embed").argv(600.0))

    assert options.max_tasks <= EMBED_BATCH_LIMIT


def test_every_planned_stage_builds_arguments_the_cli_accepts() -> None:
    plan = build_plan(facts({spec.id: 5 for spec in STAGES}))

    assert len(plan.stages) == len(STAGES)
    for planned in plan.stages:
        argv = stage_by_id(planned.stage).argv(600.0)
        assert accepts(argv), argv


def test_the_reader_reads_each_summary_once_and_folds_the_sweep_into_capture() -> None:
    machine = FakeMachine(
        ready_by_kinds={"capture_screenshot": 2, "render_page": 7},
        embeddings=11,
        cards={"tr": 4, "uk": 3},
        pages=5,
        missing=3,
    )
    context = PlanContext(
        embedding_model="@cf/baai/bge-m3",
        tail_locales=("tr",),
        llm_model="@cf/qwen/qwen3-30b-a3b-fp8",
    )

    read = read_plan_facts(machine, context)

    assert read.ready["capture"] == 5
    assert read.ready["render"] == 7
    assert read.ready["embed"] == 11
    assert read.ready["card_translation"] == 7
    assert read.ready["card_tail"] == 4
    assert read.ready["page_translation"] == 5
    assert read.unconfigured == frozenset()
    assert all(count == 1 for count in machine.calls.values())


def test_the_reader_marks_the_model_and_the_tail_unconfigured_when_they_are_not_set() -> None:
    context = PlanContext(
        embedding_model="@cf/baai/bge-m3",
        tail_locales=(),
        llm_model="",
    )

    read = read_plan_facts(FakeMachine(), context)

    assert read.unconfigured == frozenset({"llm", "card_tail"})
