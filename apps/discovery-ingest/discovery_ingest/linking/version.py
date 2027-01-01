"""The linker version (I4): a hash of every input that changes what the linker writes (D2, the gate)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from discovery_ingest.linking.chooser import FIRST_TOKENS, REPAIR_TOKENS
from discovery_ingest.linking.prompts import SYSTEM, USER_TEMPLATE
from discovery_ingest.linking.retrieval import NEAREST
from discovery_ingest.linking.settings import LinkSettings
from discovery_ingest.linking.split import SPLIT_PATTERN


@dataclass(frozen=True, slots=True)
class LinkerInputs:
    """Every input of the linker whose change needs a new ``items eval`` before the version may write (N-25)."""

    finder_model: str
    confirm_model: str
    embedding_model: str
    top_k: int
    split_pattern: str
    system: str
    user_template: str
    first_tokens: int
    repair_tokens: int


def current_inputs(settings: LinkSettings) -> LinkerInputs:
    """Return the inputs of the linker as the code and ``settings`` define them now."""
    return LinkerInputs(
        finder_model=settings.link_finder_model,
        confirm_model=settings.link_confirm_model,
        embedding_model=settings.link_embedding_model,
        top_k=NEAREST,
        split_pattern=SPLIT_PATTERN.pattern,
        system=SYSTEM,
        user_template=USER_TEMPLATE,
        first_tokens=FIRST_TOKENS,
        repair_tokens=REPAIR_TOKENS,
    )


def linker_version(inputs: LinkerInputs) -> str:
    """Return ``link-`` and the first twelve hex digits of the SHA-256 of ``inputs``, as JSON with sorted keys."""
    payload = json.dumps(asdict(inputs), sort_keys=True, ensure_ascii=False)
    return "link-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
