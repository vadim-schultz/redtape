"""The linker's embedding adapter: texts go to the link embedding model in batches of ``EMBED_BATCH_LIMIT`` (D2, step 4)."""

from __future__ import annotations

from collections.abc import Sequence

from discovery_ingest.extract.embedding.client import EMBED_BATCH_LIMIT, CloudflareEmbeddingClient
from discovery_ingest.linking.settings import LinkSettings


class CloudflareTextEmbedder:
    """Embed texts with the linker's model, one batch of at most ``EMBED_BATCH_LIMIT`` texts per request."""

    def __init__(self, client: CloudflareEmbeddingClient) -> None:
        """Keep the embedding client, which already names the linker's model."""
        self._client = client

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per text, in the order of ``texts``."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_LIMIT):
            result = self._client.embed(texts[start : start + EMBED_BATCH_LIMIT])
            vectors.extend(list(vector) for vector in result.vectors)
        return vectors


def link_text_embedder(settings: LinkSettings) -> CloudflareTextEmbedder:
    """Return the adapter that embeds with ``LINK_EMBEDDING_MODEL``; missing credentials raise :class:`ValueError`."""
    return CloudflareTextEmbedder(CloudflareEmbeddingClient(settings, model=settings.link_embedding_model))
