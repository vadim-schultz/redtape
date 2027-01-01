"""The linker's settings: its own models and concurrency, never the search embedding model (D2, step 4)."""

from __future__ import annotations

import pytest
from discovery_ingest.linking.settings import LinkSettings
from pydantic import ValidationError


def test_link_models_come_from_their_own_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Happy path: the linker reads its three models and its concurrency, and EMBEDDING_MODEL stays with search."""
    monkeypatch.setenv("LINK_EMBEDDING_MODEL", "@cf/example/link-embedding")
    monkeypatch.setenv("EMBEDDING_MODEL", "@cf/example/search-embedding")
    monkeypatch.setenv("LINK_CONCURRENCY", "3")

    settings = LinkSettings()

    assert settings.link_embedding_model == "@cf/example/link-embedding"
    assert settings.embedding_model == "@cf/example/search-embedding"
    assert settings.link_concurrency == 3


def test_link_concurrency_below_one_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative path: a concurrency of zero is not a setting, so the linker does not start."""
    monkeypatch.setenv("LINK_CONCURRENCY", "0")

    with pytest.raises(ValidationError):
        LinkSettings()
