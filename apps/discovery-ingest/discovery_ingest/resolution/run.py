"""``resolve drain``: the bounds of one drain, the checks that come before it, and the adjudicator the model setting selects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from discovery_ingest.budget import BudgetGuard
from discovery_ingest.extract.llm.client import LlmResult
from discovery_ingest.extract.llm.errors import LlmError, LlmInvalidOutput
from discovery_ingest.extract.llm.meter import RESOURCE, NeuronMeter, open_neuron_meter
from discovery_ingest.extract.llm.prices import known_models
from discovery_ingest.llm_settings import LlmSettings
from discovery_ingest.resolution.adapter import ResolveModelClient, VerdictModel
from discovery_ingest.resolution.adjudicate import AbstainAdjudicator, ModelAdjudicator
from discovery_ingest.resolution.budget import reserve_for_call
from discovery_ingest.resolution.drain import report_without_claim, run_resolve_drain
from discovery_ingest.resolution.machine import ResolutionMachine
from discovery_ingest.resolution.prompt import ResolveRequest
from discovery_ingest.resolution.refusal import refuse
from discovery_ingest.schemas import DrainReport
from discovery_ingest.worker.drain_loop import Finish
from discovery_ingest.worker.llm_setup import EXIT_MISSING_SETTINGS, EXIT_NOT_READY, LlmSetupError
from discovery_ingest.worker.policy import DrainPolicy
from discovery_ingest.worker.resolve_batch import ResolveContext

DEFAULT_NEURON_BUDGET: Final = 1000.0
"""Neurons one resolve run may spend; the day's ledger is shared with the embedding and extraction drains."""


@dataclass(frozen=True, slots=True)
class ResolveOptions:
    """The bounds of one resolution drain as the operator gave them."""

    max_tasks: int = 20
    max_batches: int = 1
    time_budget_seconds: float | None = None
    neuron_budget: float = DEFAULT_NEURON_BUDGET

    def policy(self) -> DrainPolicy:
        """Return the validated policy, or raise :class:`ValueError` naming the bound that is out of range."""
        return DrainPolicy(
            max_tasks=self.max_tasks,
            max_batches=self.max_batches,
            time_budget_seconds=self.time_budget_seconds,
            neuron_budget=self.neuron_budget,
        )


@dataclass(frozen=True, slots=True)
class ResolveEnv:
    """What one drain runs on: the machine, the Workers AI settings and the model; ``model`` is ``None`` when unset."""

    machine: ResolutionMachine
    llm: LlmSettings
    model: str | None


@dataclass(frozen=True, slots=True)
class MeteredModel:
    """A verdict model whose every call reserves its neurons on the run's meter first, then settles them."""

    llm: VerdictModel
    meter: NeuronMeter
    model: str

    def answer(self, request: ResolveRequest) -> LlmResult:
        """Return the model's answer to ``request``; a refused call refunds its reservation and may stop the drain."""
        reservation = reserve_for_call(self.meter, self.model, request)
        try:
            result = self.llm.answer(request)
        except LlmInvalidOutput:
            raise  # the call was billed, so its reservation stays, as the verdict adjudicator keeps it
        except LlmError as err:
            refuse(self.meter, reservation, err)
            raise
        self.meter.settle(reservation, result)
        return result


def run_resolve(options: ResolveOptions, env: ResolveEnv) -> DrainReport:
    """Run one drain: with no model every packet abstains and no summary runs; with a model, setup checks run first."""
    policy = options.policy()
    if env.model is None:
        return run_resolve_drain(ResolveContext(env.machine.resolution, AbstainAdjudicator(), policy.max_tasks), policy)
    _check_model(env.llm, env.machine, env.model)
    meter = open_neuron_meter(options.neuron_budget, BudgetGuard(env.machine.budget))
    if meter is None:
        return report_without_claim(env.machine.resolution, Finish("llm_budget"))
    client = ResolveModelClient(env.llm, model=env.model)
    adjudicator = ModelAdjudicator(llm=client, meter=meter, model=env.model)
    summarizer = MeteredModel(llm=client, meter=meter, model=env.model)
    ctx = ResolveContext(env.machine.resolution, adjudicator, policy.max_tasks, summarizer)
    return run_resolve_drain(ctx, policy)


def _check_model(llm: LlmSettings, machine: ResolutionMachine, model: str) -> None:
    """Raise :class:`LlmSetupError` when the model has no price, the credentials are missing or the ledger is unreadable."""
    _check_price(model)
    _check_credentials(llm)
    _check_ledger(machine)


def _check_price(model: str) -> None:
    if model not in known_models():
        raise LlmSetupError(
            f"RESOLVE_LLM_MODEL {model} has no neuron price; known: {', '.join(known_models())}", EXIT_MISSING_SETTINGS
        )


def _check_credentials(llm: LlmSettings) -> None:
    missing = llm.missing_ai_credentials()
    if missing:
        raise LlmSetupError(
            f"resolve drain needs these environment variables: {', '.join(missing)}", EXIT_MISSING_SETTINGS
        )


def _check_ledger(machine: ResolutionMachine) -> None:
    if BudgetGuard(machine.budget).remaining(RESOURCE).ledger_unavailable:
        raise LlmSetupError(
            "cannot read the neuron budget ledger (GET /machine/budgets); resolve drain will not spend without it",
            EXIT_NOT_READY,
        )
