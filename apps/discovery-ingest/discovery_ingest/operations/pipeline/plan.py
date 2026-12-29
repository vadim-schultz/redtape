"""The plan: which stages have ready work now. Pure: no I/O, no clock."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import BaseModel

from discovery_ingest.operations.pipeline.deadline import RUN_CEILING_SECONDS
from discovery_ingest.operations.pipeline.stages import FIRST_PASS, STAGES, StageSpec


@dataclass(frozen=True, slots=True)
class PlanFacts:
    """What the planner knows: the ready work per stage, and the stages that cannot run.

    ``unconfigured`` names the stages that cannot run here (no model, no tail locales); they are omitted, not planned.
    """

    ready: Mapping[str, int]
    unconfigured: frozenset[str] = frozenset()


class PlannedStage(BaseModel):
    """A stage with ready work, its phase and how many tasks it saw."""

    stage: str
    phase: int
    ready: int


class OmittedStage(BaseModel):
    """A stage the plan left out, with the reason and the phase it would have run in."""

    stage: str
    phase: int
    reason: str


class PipelinePlan(BaseModel):
    """The stages to plan, the stages left out, and the fixed ceiling the run is held to."""

    ceiling_seconds: float
    stages: list[PlannedStage]
    omitted: list[OmittedStage]


def build_plan(facts: PlanFacts, phases: Mapping[str, int] = FIRST_PASS) -> PipelinePlan:
    """Plan each stage named in ``phases`` (stage id to phase), in run order, from ``facts``."""
    selected = [spec for spec in STAGES if spec.id in phases]
    outcomes = [_plan_one(spec, phases[spec.id], facts) for spec in selected]
    planned = [item for item in outcomes if isinstance(item, PlannedStage)]
    omitted = [item for item in outcomes if isinstance(item, OmittedStage)]
    return PipelinePlan(ceiling_seconds=RUN_CEILING_SECONDS, stages=planned, omitted=omitted)


def _plan_one(spec: StageSpec, phase: int, facts: PlanFacts) -> PlannedStage | OmittedStage:
    """Plan one stage, or say why it is left out."""
    reason = _skip_reason(spec, facts)
    if reason is not None:
        return OmittedStage(stage=spec.id, phase=phase, reason=reason)
    return PlannedStage(stage=spec.id, phase=phase, ready=facts.ready[spec.id])


def _skip_reason(spec: StageSpec, facts: PlanFacts) -> str | None:
    """Return why ``spec`` cannot be planned from ``facts``, or ``None`` when it can."""
    if spec.id in facts.unconfigured:
        return "not configured"
    if facts.ready.get(spec.id, 0) <= 0:
        return "no ready work"
    return None
