"""Settings of the linker: its finder, confirmer and embedding models, its concurrency and its request timeout (D2)."""

from __future__ import annotations

from pydantic import Field

from discovery_ingest.llm_settings import LlmSettings

DEFAULT_FINDER_MODEL = "@cf/deepseek-ai/deepseek-v4.1-flash-1214"
"""The model that proposes links; the probe measured it with the confirmer (N-10)."""
DEFAULT_CONFIRM_MODEL = "@cf/zai-org/glm-5.3"
"""The model that confirms a proposed link; a link is kept only when both models name it."""
DEFAULT_LINK_EMBEDDING_MODEL = "@cf/baai/bge-m3"
"""The embedding model that retrieves candidates; it is not the search model (``EMBEDDING_MODEL``)."""
DEFAULT_LINK_CONCURRENCY = 8
"""Entries decided at the same time; ``--concurrency`` overrides it."""
DEFAULT_LINK_TIMEOUT_SECONDS = 240.0
"""The request timeout of a reasoning call; the probe used the same value."""
LINK_START_INTERVAL_SECONDS = 3.0
"""Seconds between request starts of ``items link``, shared by its threads.

The Workers AI limits page (read 2026-12-31, page date 2026-12-11) gives 20 requests a minute per model for paid
models, and 300 a minute by default for text generation. It does not say which models count as paid. The interval
follows the paid figure, which is the conservative one. The page is:
https://developers.cloudflare.com/workers-ai/platform/limits/
"""


class LinkSettings(LlmSettings):
    """Workers AI models and limits of the linker, read from the environment only."""

    link_finder_model: str = Field(default=DEFAULT_FINDER_MODEL, min_length=1, validation_alias="LINK_FINDER_MODEL")
    link_confirm_model: str = Field(default=DEFAULT_CONFIRM_MODEL, min_length=1, validation_alias="LINK_CONFIRM_MODEL")
    link_embedding_model: str = Field(
        default=DEFAULT_LINK_EMBEDDING_MODEL, min_length=1, validation_alias="LINK_EMBEDDING_MODEL"
    )
    link_concurrency: int = Field(default=DEFAULT_LINK_CONCURRENCY, ge=1, validation_alias="LINK_CONCURRENCY")
    llm_request_timeout_seconds: float = Field(
        default=DEFAULT_LINK_TIMEOUT_SECONDS, gt=0, validation_alias="LINK_REQUEST_TIMEOUT_SECONDS"
    )
