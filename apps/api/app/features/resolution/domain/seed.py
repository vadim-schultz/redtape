"""The seed of known links: alias texts that must resolve to a document, and document pairs that must stay apart."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator


class MustLink(BaseModel):
    """An alias text that must resolve to the document with ``document_key``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alias: str
    document_key: str


class CannotLink(BaseModel):
    """Two document keys that must never share one document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    left: str
    right: str


class ResolutionSeed(BaseModel):
    """The known links that seed the resolver. Every key that a link names must be in ``document_keys``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    document_keys: tuple[str, ...]
    must_link: tuple[MustLink, ...] = ()
    cannot_link: tuple[CannotLink, ...] = ()

    @model_validator(mode="after")
    def _keys_are_declared(self) -> Self:
        """Reject a link that names a document key that ``document_keys`` does not declare."""
        unknown = sorted(_referenced_keys(self) - set(self.document_keys))
        if unknown:
            raise ValueError(f"links name unknown document keys: {', '.join(unknown)}")
        return self


def _referenced_keys(seed: ResolutionSeed) -> set[str]:
    """Return every document key that a must-link or cannot-link pair names."""
    keys = {link.document_key for link in seed.must_link}
    keys.update(key for pair in seed.cannot_link for key in (pair.left, pair.right))
    return keys
