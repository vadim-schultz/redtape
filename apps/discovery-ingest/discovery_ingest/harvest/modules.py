"""xZufi modules of a PVOG payload and the table that says which ones hold entries."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from discovery_ingest.harvest.text import Fragment, collapse, list_entries
from discovery_ingest.schemas import EntryKind


class Link(BaseModel):
    """One link of a module; either part may be missing in the payload."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    uri: str | None = None


class Module(BaseModel):
    """The fields of one xZufi module that the harvester reads."""

    model_config = ConfigDict(extra="ignore")

    code: str = ""
    text: str | None = None
    filled: bool = False
    links: list[Link] = []

    @field_validator("links", mode="before")
    @classmethod
    def _keep_link_objects(cls, value: object) -> list[object]:
        return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


Strategy = Callable[[Module], list[Fragment]]


@dataclass(frozen=True, slots=True)
class ModuleSelector:
    """The kind of entry a module holds and how to split the module into fragments."""

    kind: EntryKind
    strategy: Strategy


def _text_fragments(module: Module) -> list[Fragment]:
    return list_entries(module.text or "")


def _link_fragments(module: Module) -> list[Fragment]:
    links = [(collapse(link.title or ""), (link.uri or "").strip()) for link in module.links]
    return [Fragment(title, None, uri) for title, uri in links if title and uri]


MODULE_SELECTORS: dict[str, ModuleSelector] = {
    "08": ModuleSelector("requirement", _text_fragments),  # Erforderliche Unterlagen
    "14": ModuleSelector("form", _link_fragments),  # Formulare
}


def _parse_module(entry: dict[str, object]) -> Module | None:
    try:
        return Module.model_validate(entry)
    except ValidationError:
        return None


def selected_modules(raw_payload: dict[str, object]) -> list[Module]:
    """Return the filled modules of ``raw_payload.details`` that ``MODULE_SELECTORS`` names."""
    details = raw_payload.get("details")
    entries = [entry for entry in details if isinstance(entry, dict)] if isinstance(details, list) else []
    modules = [module for entry in entries if (module := _parse_module(entry)) is not None]
    return [module for module in modules if module.filled and module.code in MODULE_SELECTORS]
