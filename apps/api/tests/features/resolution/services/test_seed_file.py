"""The committed seed: it validates against the seed model and keeps the unresolved gold labels out."""

from __future__ import annotations

from app.features.resolution.services.known_links import load_seed
from app.features.resolution.domain.seed import ResolutionSeed

UNRESOLVED_LABELS = frozenset({"multi", "none", "unclear"})


def test_seed_file_validates_against_the_seed_model() -> None:
    """Happy path: the seed file loads into the seed model, with must-link aliases and cannot-link pairs."""
    seed = load_seed()

    assert isinstance(seed, ResolutionSeed)
    assert len(seed.must_link) > 0
    assert len(seed.cannot_link) > 0


def test_seed_file_keeps_multi_none_and_unclear_labels_out() -> None:
    """Negative path: no multi, none or unclear label becomes a document key or a must-link alias's key."""
    seed = load_seed()

    assert UNRESOLVED_LABELS.isdisjoint(seed.document_keys)
    assert UNRESOLVED_LABELS.isdisjoint(link.document_key for link in seed.must_link)
