"""What one run used of a model provider: a count that reports and never refuses a call."""

from __future__ import annotations

import threading


class UsageCounter:
    """Add up the neurons and model calls of one run; safe to share between the workers of a drain."""

    def __init__(self) -> None:
        """Start at zero."""
        self._lock = threading.Lock()
        self._neurons = 0.0
        self._llm_calls = 0

    @property
    def neurons(self) -> float:
        """The neurons counted so far."""
        return self._neurons

    @property
    def llm_calls(self) -> int:
        """The model calls counted so far, repair and failed attempts included."""
        return self._llm_calls

    def count_call(self) -> None:
        """Count one model call, before it goes out."""
        with self._lock:
            self._llm_calls += 1

    def count_neurons(self, neurons: float | None) -> None:
        """Add what a call cost; ``None``, a cost nobody reported or priced, adds nothing."""
        if neurons is None:
            return
        with self._lock:
            self._neurons += neurons
