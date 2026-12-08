"""Candidate identity: the name a candidate resolves under, and the stable key of the document it names."""

from __future__ import annotations

from dataclasses import dataclass

from app.features.resolution.domain.names import NameKey, UnresolvableName, name_key
from app.features.resolution.services.errors import CandidateRejected
from app.features.resolution.services.known_links import KnownLinks
from app.models.discovery.discovery_document_candidate import DiscoveryDocumentCandidate
from app.models.search import CANONICAL_LOCALE
from app.shared.slugs import pick_title, slugify


@dataclass(frozen=True, slots=True)
class CandidateIdentity:
    """The title a candidate resolves from, its name key, and the document key that a singleton takes."""

    source_title: str
    name: NameKey
    key: str


def identify(candidate: DiscoveryDocumentCandidate, known: KnownLinks) -> CandidateIdentity:
    """Return the identity of ``candidate``. The key is computed once here and is then kept on the document.

    A must-link alias sets the key from the seed. Otherwise the key is the slug of the name.
    Raises :class:`CandidateRejected` when the title has no usable name, or the name has no usable slug.
    """
    source = _source_title(candidate.title_i18n)
    name = name_key(source)
    if isinstance(name, UnresolvableName):
        raise CandidateRejected(f"the title {source!r} has no usable name")
    return CandidateIdentity(source_title=source, name=name, key=known.key_for(name) or _slug(name))


def _source_title(title_i18n: dict[str, str]) -> str:
    """Return the German title, or the first other title when there is no German one."""
    return title_i18n.get(CANONICAL_LOCALE, "").strip() or pick_title(title_i18n)


def _slug(name: NameKey) -> str:
    """Return the slug of ``name``, rejecting a name with no ASCII letter to build it from."""
    try:
        return slugify(name.value)
    except ValueError as error:
        raise CandidateRejected(str(error)) from error
