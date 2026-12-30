"""``resolve drain``: the bounds of one drain, the checks that come before it, and the adjudicator the model setting selects."""

from __future__ import annotations

from dataclasses import dataclass

from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.extract.llm.errors import LlmError, LlmInvalidOutput
from discovery_ingest.extract.llm.prices import actual_neurons
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.adapter import ResolveModelClient, VerdictModel
from discovery_ingest.resolution.adjudicate import AbstainAdjudicator, ModelAdjudicator
from discovery_ingest.resolution.drain import run_resolve_drain
from discovery_ingest.resolution.machine import ResolutionMachine
from discovery_ingest.resolution.prompt import ResolveRequest
from discovery_ingest.resolution.refusal import refuse
from discovery_ingest.schemas import DrainReport
from discovery_ingest.usage import UsageCounter
from discovery_ingest.worker.llm_setup import EXIT_MISSING_SETTINGS, LlmSetupError
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.resolve_batch import ResolveContext


@dataclass(frozen=True, slots=True)
class ResolveOptions:
    """The bounds of one resolution drain as the operator gave them."""

    max_tasks: int = 20
    max_batches: int = 1
    time_budget_seconds: float | None = None

    def policy(self) -> DrainPolicy:
        """Return the validated policy, or raise :class:`ValueError` naming the bound that is out of range."""
        return DrainPolicy(
            max_tasks=self.max_tasks,
            max_batches=self.max_batches,
            time_budget_seconds=self.time_budget_seconds,
        )


@dataclass(frozen=True, slots=True)
class ResolveEnv:
    """What one drain runs on: the machine, the Workers AI settings and the model; ``model`` is ``None`` when unset."""

    machine: ResolutionMachine
    llm: LlmSettings
    model: str | None


@dataclass(frozen=True, slots=True)
class CountedModel:
    """A verdict model whose every call adds the neurons it cost to the run's usage."""

    llm: VerdictModel
    usage: UsageCounter

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Return the model's answer to ``request``; a refused call may stop the drain."""
        try:
            result = self.llm.answer(request)
        except LlmInvalidOutput:
            raise  # an unreadable answer is the caller's to judge, not a refused call
        except LlmError as err:
            refuse(err)
            raise
        self.usage.count_neurons(actual_neurons(result))
        return result


def run_resolve(options: ResolveOptions, env: ResolveEnv) -> DrainReport:
    """Run one drain: with no model every packet abstains and no summary runs; with a model, credentials are checked."""
    policy = options.policy()
    if env.model is None:
        return run_resolve_drain(ResolveContext(env.machine.resolution, AbstainAdjudicator(), policy.max_tasks), policy)
    _check_credentials(env.llm)
    usage = UsageCounter()
    client = ResolveModelClient(env.llm, model=env.model)
    adjudicator = ModelAdjudicator(llm=client, usage=usage)
    summarizer = CountedModel(llm=client, usage=usage)
    ctx = ResolveContext(env.machine.resolution, adjudicator, policy.max_tasks, summarizer)
    return run_resolve_drain(ctx, policy)


def _check_credentials(llm: LlmSettings) -> None:
    missing = llm.missing_ai_credentials()
    if missing:
        raise LlmSetupError(
            f"resolve drain needs these environment variables: {', '.join(missing)}", EXIT_MISSING_SETTINGS
        )
