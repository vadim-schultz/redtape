"""Choose a candidate extraction model from its gold-set measurements (K5).

A candidate is selected only when it meets the extraction gold gate (I5) against the current model: its grounded
rate and its category tag agreement on the gold pages do not drop (D-25). Precision and recall are reported, not gated.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GoldResult:
    """One model's measurements on the gold pages, as :func:`summarise` reports them."""

    model: str
    grounded_rate: float
    category_tag_agreement: float
    document_precision: float
    document_recall: float


@dataclass(frozen=True, slots=True)
class ModelComparison:
    """The current model's measurements and each candidate's, on the same gold pages."""

    baseline: GoldResult
    candidates: tuple[GoldResult, ...]


def select_model(comparison: ModelComparison) -> GoldResult | None:
    """Return the candidate that meets the gate with the best tag agreement, or ``None`` when none does."""
    raise NotImplementedError("K5 loop 1: the selection rule is not written yet")
