"""The ledger state of one budget resource in its current period: cap, spend and exhaustion."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.features.discovery.domain.budget_resources import BudgetResource


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """One resource in its current period; a ``None`` cap is unlimited."""

    resource: BudgetResource
    period: str
    cap: int | None
    used: Decimal
    exhausted: bool

    @property
    def remaining(self) -> Decimal | None:
        """Capacity left, never negative (a correction may push ``used`` past the cap); ``None`` when unlimited."""
        if self.cap is None:
            return None
        return max(Decimal(self.cap) - self.used, Decimal(0))


def fits_within(amount: Decimal, cap: int | None) -> bool:
    """Return whether ``amount`` may be granted under ``cap``; an unlimited cap (``None``) grants any amount."""
    return cap is None or amount <= cap
