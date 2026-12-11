"""The summary prompt ``summary-v1``: a closed packet of excerpts, answered as one German summary at temperature 0."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from discovery_ingest.resolution.prompt import ResolveRequest

SUMMARY_PROMPT_VERSION: Final = "summary-v1"
"""The wording version; a stored summary names the prompt that wrote it."""


def build_summary_request(excerpts: Sequence[str]) -> ResolveRequest:
    """Return the request that asks for a summary of ``excerpts``, and only of them."""
    raise NotImplementedError("summary-v1 request is not written yet")
