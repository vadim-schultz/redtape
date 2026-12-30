"""Put the excerpt bundle of each candidate a batch writes into, before its rows; point the candidates at them (S6)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select

from app.features.discovery.domain.errors import CandidateNotFoundError
from app.features.discovery.domain.excerpt_bundle import (
    EXCERPT_BUNDLE_KIND,
    BundleTarget,
    PendingBundle,
    bundle_body,
    merged,
)
from app.features.discovery.repositories import DiscoveryRepository
from app.features.discovery.services.excerpt_stored import ExcerptBundleReader, stored_texts
from app.features.discovery.services.excerpt_targets import edge_targets, mention_targets
from app.models.discovery import DiscoveryDocumentCandidate
from app.schema.discovery.candidate_edges import CandidateEdgesRequest
from app.schema.discovery.candidates import CandidateMentionsRequest
from app.shared.object_store import ObjectStore
from app.shared.static_content import StaticContentStore


class ExcerptBundleWriter:
    """Put one excerpt bundle per candidate a batch writes into, and attach the pointers after the rows."""

    def __init__(self, repository: DiscoveryRepository, object_store: ObjectStore | None) -> None:
        """Bind the writer to ``repository`` and ``object_store``; raise ``ObjectStoreUnavailableError`` when it is ``None``."""
        self._repo = repository
        self._blobs = StaticContentStore(object_store)
        self._reader = ExcerptBundleReader(object_store)

    def put_for_mentions(self, body: CandidateMentionsRequest) -> list[PendingBundle]:
        """Put the bundles that ``body`` changes; call before the mention rows are written."""
        return self._put_targets(mention_targets(self._repo, body.items))

    def put_for_edges(self, body: CandidateEdgesRequest) -> list[PendingBundle]:
        """Put the bundles that ``body`` changes; call before the edge rows are written."""
        return self._put_targets(edge_targets(self._repo, body.items))

    def attach(self, pending: Sequence[PendingBundle]) -> None:
        """Point each candidate at its bundle; call after the rows are written, in the same transaction."""
        for bundle in pending:
            candidate = self._repo.get_candidate_by_key(jurisdiction_id=bundle.jurisdiction_id, key=bundle.key)
            if candidate is None:
                raise CandidateNotFoundError()
            candidate.set_excerpt_bundle_pointer(bundle.pointer)
        self._repo.flush()

    def _put_targets(self, targets: Sequence[BundleTarget]) -> list[PendingBundle]:
        """Lock the existing candidates of ``targets``, then put each bundle from the excerpts the locks leave stored."""
        self._lock_existing(targets)
        return [self._put(target) for target in targets]

    def _lock_existing(self, targets: Sequence[BundleTarget]) -> None:
        """Lock the rows of the existing candidates in id order, so concurrent writers queue and none misses an excerpt."""
        ids = sorted(target.candidate_id for target in targets if target.candidate_id is not None)
        if not ids:
            return
        stmt = (
            select(DiscoveryDocumentCandidate.id)
            .where(DiscoveryDocumentCandidate.id.in_(ids))
            .order_by(DiscoveryDocumentCandidate.id)
            .with_for_update()
        )
        self._repo.session.execute(stmt).all()

    def _put(self, target: BundleTarget) -> PendingBundle:
        """Put the bundle of ``target``: its stored excerpts merged with the request's, under its content hash."""
        texts = merged(stored_texts(self._reader, self._existing(target.candidate_id)), target.texts)
        entity = f"{target.jurisdiction_id}/{target.key}"
        pointer = self._blobs.put_json(EXCERPT_BUNDLE_KIND, entity, bundle_body(texts))
        return PendingBundle(target.jurisdiction_id, target.key, pointer)

    def _existing(self, candidate_id: UUID | None) -> DiscoveryDocumentCandidate | None:
        """Return the candidate row of ``candidate_id``, or ``None`` for a target that has no row yet."""
        return None if candidate_id is None else self._repo.session.get(DiscoveryDocumentCandidate, candidate_id)
