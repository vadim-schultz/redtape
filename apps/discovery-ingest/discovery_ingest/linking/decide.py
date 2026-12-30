"""Decide one entry: the finder names links, the confirmer keeps the links it also names, and the decision body (D2, step 6)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from discovery_ingest.items.models import EntryDecisionPut, EntryDecisionRead, EntryLinkOut
from discovery_ingest.linking.chooser import Chooser
from discovery_ingest.linking.due import DecisionKey, attempts_after
from discovery_ingest.linking.retrieval import Candidate

Outcome = Literal["decided", "invalid"]


@dataclass(frozen=True, slots=True)
class LinkModels:
    """The two models that decide an entry: the one that finds the links and the one that confirms them."""

    finder: Chooser
    confirmer: Chooser


@dataclass(frozen=True, slots=True)
class Verdict:
    """What the two models decided for one entry: its outcome, the chosen candidates and the models' names."""

    outcome: Outcome
    links: tuple[Candidate, ...]
    finder_model: str
    confirmer_model: str


def decide_entry(entry: str, candidates: Sequence[Candidate], models: LinkModels) -> Verdict:
    """Return the verdict: a link is kept when the finder and the confirmer both name its candidate."""
    numbers = _linked_numbers(entry, [candidate.name for candidate in candidates], models)
    if numbers is None:
        return _verdict("invalid", (), models)
    return _verdict("decided", tuple(candidates[number - 1] for number in numbers), models)


def decision_body(verdict: Verdict, key: DecisionKey, prior: EntryDecisionRead | None) -> EntryDecisionPut:
    """Return the decision to put for ``verdict``, with the attempts that ``prior`` leaves to it."""
    return EntryDecisionPut(
        linker_version=key.linker_version,
        candidates_sha256=key.candidates_sha256,
        outcome=verdict.outcome,
        attempts=attempts_after(prior, key),
        links=_links(verdict),
    )


def _links(verdict: Verdict) -> list[EntryLinkOut]:
    """Return one link per chosen candidate, each with the names of the two models."""
    return [
        EntryLinkOut(
            document_id=candidate.document_id,
            finder_model=verdict.finder_model,
            confirmer_model=verdict.confirmer_model,
        )
        for candidate in verdict.links
    ]


def _linked_numbers(entry: str, names: list[str], models: LinkModels) -> tuple[int, ...] | None:
    """Return the numbers both models name, ``()`` when the finder names none, or ``None`` for an invalid reply."""
    found = models.finder.choose(entry, names)
    if found is None or not found:
        return found
    confirmed = models.confirmer.choose(entry, names)
    if confirmed is None:
        return None
    return tuple(sorted(set(found) & set(confirmed)))


def _verdict(outcome: Outcome, links: tuple[Candidate, ...], models: LinkModels) -> Verdict:
    return Verdict(outcome, links, models.finder.model, models.confirmer.model)
