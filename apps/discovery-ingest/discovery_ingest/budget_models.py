"""Budget ledger payloads exchanged with the machine API."""

from __future__ import annotations

import math
from typing import Annotated, Literal, TypeGuard, get_args

from pydantic import BaseModel, BeforeValidator, model_validator


def _admit_null_remaining(value: float | None) -> float | None:
    """Pass ``remaining`` through: a null is admitted here, then the model maps an unlimited null and refuses a capped one."""
    return value


UnboundedRemaining = Annotated[float, BeforeValidator(_admit_null_remaining, json_schema_input_type=float | None)]
"""A remaining value in Python; the validation schema admits null, which the API sends for an unlimited resource."""

BudgetResource = Literal[
    "r2_class_a",
    "r2_class_b",
    "browser_seconds",
    "neurons",
    "actions_minutes",
    "azure_translator_chars",
]
BUDGET_RESOURCES: tuple[BudgetResource, ...] = get_args(BudgetResource)


def is_budget_resource(name: str) -> TypeGuard[BudgetResource]:
    """Return whether ``name`` is a resource the ledger guards."""
    return name in BUDGET_RESOURCES


class BudgetRow(BaseModel):
    """One resource in its current period; a null ``cap`` is unlimited and its ``remaining`` reads as infinity."""

    resource: BudgetResource
    period: str
    cap: int | None
    used: float
    remaining: UnboundedRemaining
    exhausted: bool

    @model_validator(mode="before")
    @classmethod
    def _unlimited_remaining_is_unbounded(cls, value: object) -> object:
        """Read a null ``remaining`` of an unlimited row (a null ``cap``) as ``math.inf``; a capped row must say what is left."""
        if not isinstance(value, dict) or value.get("cap") is not None or value.get("remaining") is not None:
            return value
        return {**value, "remaining": math.inf}


class BudgetSnapshot(BaseModel):
    """Every resource in its current period."""

    items: list[BudgetRow]


class BudgetReservation(BaseModel):
    """The ledger's answer to a reservation; a denial arrives as HTTP 409 with ``granted`` false.

    ``remaining`` is ``None`` for an unlimited resource, which has no remainder to report.
    """

    granted: bool
    remaining: float | None
