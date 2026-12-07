"""Seed schema: must-link and cannot-link pairs parse, and a pair that names an unknown document key is rejected."""

from __future__ import annotations

import pytest
from app.features.resolution.domain.seed import CannotLink, MustLink, ResolutionSeed
from pydantic import ValidationError

SEED = {
    "document_keys": ["reisepass", "kinderreisepass", "personalausweis"],
    "must_link": [{"alias": "Antrag auf Reisepass", "document_key": "reisepass"}],
    "cannot_link": [{"left": "reisepass", "right": "kinderreisepass"}],
}


def test_seed_parses_must_link_and_cannot_link_pairs() -> None:
    """The must-link alias and the cannot-link pair parse into typed pairs."""
    seed = ResolutionSeed.model_validate(SEED)

    assert seed.must_link == (MustLink(alias="Antrag auf Reisepass", document_key="reisepass"),)
    assert seed.cannot_link == (CannotLink(left="reisepass", right="kinderreisepass"),)


def test_seed_rejects_an_unknown_document_key() -> None:
    """A cannot-link pair that names a key outside document_keys is rejected with a validation error."""
    unknown = {**SEED, "cannot_link": [{"left": "reisepass", "right": "passport-x"}]}

    with pytest.raises(ValidationError, match="passport-x"):
        ResolutionSeed.model_validate(unknown)
