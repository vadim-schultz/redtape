"""Report type for one fair-selection state audit run."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AuditReport:
    """Report from fair selection state audit run.

    Tracks entities checked, drift detected, and corrections applied.
    """

    pipeline: str
    entities_checked: int = 0
    drift_detected: int = 0
    corrected: int = 0
    errors: list[str] = field(default_factory=list)
