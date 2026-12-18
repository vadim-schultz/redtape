"""The excerpt bundle of one candidate: its mention and edge excerpts, keyed by their natural keys (S6)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final
from uuid import UUID

from pydantic import JsonValue

from app.models.discovery import DiscoveryMentionRole
from app.shared.static_content import StaticContentPointer

EXCERPT_BUNDLE_KIND: Final = "excerpt-bundle"
"""Key kind of the blob that holds one candidate's excerpt bundle."""


@dataclass(frozen=True, slots=True)
class BundleText:
    """One excerpt and its condition, as the bundle keeps them."""

    excerpt: str
    condition: str | None


@dataclass(slots=True)
class BundleTarget:
    """A candidate that a request writes excerpts into: its key, its row when it exists, and the texts to write."""

    jurisdiction_id: UUID
    key: str
    candidate_id: UUID | None
    texts: dict[str, BundleText] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PendingBundle:
    """A bundle that is in the store and waits for its candidate row to point at it."""

    jurisdiction_id: UUID
    key: str
    pointer: StaticContentPointer


def mention_key(catalogue_service_id: UUID, role: DiscoveryMentionRole, source_field: str) -> str:
    """Return the bundle key of a mention: its procedure, its role and its source field."""
    return f"mention:{catalogue_service_id}:{role.value}:{source_field}"


def edge_key(parent_id: UUID, required_id: UUID, catalogue_service_id: UUID) -> str:
    """Return the bundle key of an edge: both candidates and the procedure that states it."""
    return f"edge:{parent_id}:{required_id}:{catalogue_service_id}"


def merged(stored: Mapping[str, BundleText], written: Mapping[str, BundleText]) -> dict[str, BundleText]:
    """Return ``stored`` with each text of ``written`` in its place: a re-run replaces the excerpt it names."""
    return {**stored, **written}


def bundle_body(texts: Mapping[str, BundleText]) -> dict[str, JsonValue]:
    """Return the JSON object of ``texts``: one entry per key, with its excerpt and condition."""
    return {key: _entry(text) for key, text in texts.items()}


def _entry(text: BundleText) -> dict[str, JsonValue]:
    """Return the JSON object of one excerpt."""
    return {"excerpt": text.excerpt, "condition": text.condition}
