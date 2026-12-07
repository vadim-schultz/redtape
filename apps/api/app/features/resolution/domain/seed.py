"""The seed of known links: alias texts that must resolve to a document, and document pairs that must stay apart."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class MustLink(BaseModel):
    """An alias text that must resolve to the document with ``document_key``."""

    model_config = ConfigDict(frozen=True)

    alias: str
    document_key: str


class CannotLink(BaseModel):
    """Two document keys that must never share one document."""

    model_config = ConfigDict(frozen=True)

    left: str
    right: str


class ResolutionSeed(BaseModel):
    """The known links that seed the resolver."""

    model_config = ConfigDict(frozen=True, extra="ignore")
