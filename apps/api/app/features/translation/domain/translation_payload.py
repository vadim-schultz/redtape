"""The payload of one translated card: its object body, its content-addressed key and the result of a write."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.features.translation.domain.errors import TranslationObjectInvalidError
from app.models.translation import TranslationSource


class TranslationPayload(BaseModel):
    """The body of one translation object: the translated title and description and where they came from."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schema")
    unit: Literal["card"] = "card"
    locale: str
    title: str
    description: str
    source_hash: str
    source: TranslationSource
    engine: str
    model: str | None

    def to_canonical_json(self) -> bytes:
        """Return sorted-key, space-free UTF-8 JSON, so equal payloads share one content hash and one key."""
        fields = self.model_dump(mode="json", by_alias=True)
        return json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()

    @classmethod
    def from_json(cls, body: bytes) -> TranslationPayload:
        """Parse an object body; raise :class:`TranslationObjectInvalidError` when it is not a valid payload."""
        try:
            return cls.model_validate_json(body)
        except ValidationError as err:
            raise TranslationObjectInvalidError("Translation object is not a valid payload") from err


@dataclass(frozen=True, slots=True)
class StoredObject:
    """What a write produced: the object key, the SHA-256 of its bytes and their size, as the index row records them."""

    key: str
    content_sha256: str
    size_bytes: int
