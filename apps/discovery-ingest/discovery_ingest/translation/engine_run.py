"""One run's use of a translation engine: translate, add up what the answered calls used, and stop on a refusal."""

from __future__ import annotations

import threading

from discovery_ingest.translation.engine import TranslationEngine
from discovery_ingest.translation.errors import QuotaExceeded, Unauthorised
from discovery_ingest.translation.units import TranslationBatch, TranslationOutcome, UsageUnit
from discovery_ingest.worker.stop import StopDrain
from discovery_ingest.worker.tally import Tally


class EngineRun:
    """Translate batches through one engine and count the usage it reports; nothing is refused for its amount.

    Safe to share between the concurrent calls of a drain. The engine's quota and credential refusals become the
    :class:`StopDrain` the drains act on.
    """

    def __init__(self, engine: TranslationEngine) -> None:
        """Start at zero for ``engine``."""
        self._engine = engine
        self._lock = threading.Lock()
        self._amount = 0.0

    @property
    def repairs(self) -> bool:
        """The engine's declaration, unchanged: counting never decides whether a unit is repaired."""
        return self._engine.repairs

    @property
    def neurons(self) -> float:
        """Neurons used, or zero for an engine billed in another unit."""
        return round(self._used("neurons"), 1)

    @property
    def characters(self) -> int:
        """Characters billed, or zero for an engine billed in another unit."""
        return round(self._used("characters"))

    @property
    def tokens(self) -> int:
        """Subscription tokens used, or zero for an engine billed in another unit."""
        return round(self._used("subscription"))

    def record_into(self, tally: Tally) -> None:
        """Set the usage counts of a drain's ``tally`` to what this run used."""
        tally.neurons_used, tally.tokens_used, tally.characters_used = self.neurons, self.tokens, self.characters

    def translate(self, batch: TranslationBatch) -> TranslationOutcome:
        """Return the outcome and count its usage; raise :class:`StopDrain` when the provider stops the run."""
        try:
            outcome = self._engine.translate(batch)
        except QuotaExceeded as err:
            raise StopDrain("llm_quota", str(err)) from err
        except Unauthorised as err:
            raise StopDrain("error", f"the translation provider rejected the credentials: {err}") from err
        with self._lock:
            self._amount += outcome.usage.amount
        return outcome

    def _used(self, unit: UsageUnit) -> float:
        with self._lock:
            return self._amount if unit == self._engine.usage_unit else 0.0
