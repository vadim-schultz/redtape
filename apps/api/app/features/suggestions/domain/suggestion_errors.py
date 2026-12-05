"""Errors the suggestion rules raise; the controller maps each one to an HTTP status."""

from __future__ import annotations

from app.features.suggestions.domain.suggestion_results import Conflict


class UnknownTaxonomyCodeError(ValueError):
    """Raised when a canonical category code does not exist."""


class UnknownDocumentError(ValueError):
    """Raised when a requirement edge names a document outside the suggestion's jurisdiction."""


class CycleError(ValueError):
    """Raised when a requirement edge would create a direct dependency cycle."""


class PromotionConflictError(ValueError):
    """Raised when a competing suggestion won the race to promote onto the same slug or URL."""


class PayloadKindMismatchError(ValueError):
    """Raised when a payload reaches the handler of a different kind than its own."""


class UnknownJurisdictionError(ValueError):
    """Raised when neither the jurisdiction id nor the municipality code resolves."""


class DuplicateSuggestionError(ValueError):
    """Raised when a suggestion matches existing catalogue entities or pending suggestions."""

    def __init__(self, conflicts: list[Conflict]) -> None:
        """Keep the conflicts so the controller can list each duplicate in the 409 body."""
        super().__init__(f"duplicate suggestion: {len(conflicts)} conflict(s)")
        self.conflicts = conflicts


class MissingSourceUrlError(ValueError):
    """Raised when a crawler-submitted suggestion has no source_url (D9)."""
