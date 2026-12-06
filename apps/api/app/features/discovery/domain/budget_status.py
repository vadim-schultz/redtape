"""The ledger state of one budget resource in its current period: cap, spend and exhaustion."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.features.discovery.domain.budget_resources import BudgetResource


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """One resource in its current period."""

    resource: BudgetResource
    period: str
    cap: int
    used: Decimal
    exhausted: bool

    @property
    def remaining(self) -> Decimal:
        """Capacity left, never negative (a correction may push ``used`` past the cap)."""
        return max(Decimal(self.cap) - self.used, Decimal(0))
