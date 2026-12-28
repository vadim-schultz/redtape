"""Static content: one content-addressed store and pointer type for every static payload."""

from __future__ import annotations

from app.shared.static_content.errors import StaticContentInvalidError
from app.shared.static_content.keys import content_sha256, static_key
from app.shared.static_content.pointer import StaticContentPointer
from app.shared.static_content.store import JSON_CONTENT_TYPE, StaticContentStore, canonical_json

__all__ = [
    "JSON_CONTENT_TYPE",
    "StaticContentInvalidError",
    "StaticContentPointer",
    "StaticContentStore",
    "canonical_json",
    "content_sha256",
    "static_key",
]
