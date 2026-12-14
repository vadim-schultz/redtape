"""The extraction model: the JSON schema sent to the model and the validator of what comes back."""

from __future__ import annotations

import unicodedata
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, model_validator

from discovery_ingest.extract.llm.taxonomy import Taxonomy
from discovery_ingest.json_types import JsonObject, JsonSchema

MAX_NAME_LENGTH = 120
MAX_QUOTE_LENGTH = 300
MAX_CONDITION_LENGTH = 300
MAX_CATEGORY_CODES = 5
MAX_DOCUMENTS = 40
MAX_DEPENDENCIES = 40

PageKind = Literal["service", "form", "list", "login_or_error", "other"]
Role = Literal["required", "form", "issued"]


def _reject_control_characters(value: str) -> str:
    if any(unicodedata.category(char) == "Cc" for char in value):
        raise ValueError("control character in text")
    return value


def _blank_to_none(value: str | None) -> str | None:
    return value or None


_Clean = AfterValidator(_reject_control_characters)
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_NAME_LENGTH), _Clean]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUOTE_LENGTH), _Clean]
Condition = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_CONDITION_LENGTH), _Clean]
Url = Annotated[str, StringConstraints(strip_whitespace=True), _Clean]
Code = Url


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentItem(_Strict):
    """A document, form or issued document the page names, with the quote that proves it."""

    name: Name
    role: Role
    quote: Quote
    url: Annotated[Url | None, AfterValidator(_blank_to_none)] = None
    condition: Annotated[Condition | None, AfterValidator(_blank_to_none)] = None
    is_optional: bool = False


class DependencyItem(_Strict):
    """A statement that ``parent`` requires ``requires``, by document name."""

    parent: Name
    requires: Name
    quote: Quote
    condition: Annotated[Condition | None, AfterValidator(_blank_to_none)] = None


class CategoryVote(_Strict):
    """A canonical category code the page states, with the model's confidence that the page states it."""

    code: Code
    confidence: float = Field(ge=0, le=1)


class PageExtraction(_Strict):
    """Everything the model says about one page."""

    page_kind: PageKind
    category_codes: list[CategoryVote] = Field(default_factory=list, max_length=MAX_CATEGORY_CODES)
    documents: list[DocumentItem] = Field(max_length=MAX_DOCUMENTS)
    dependencies: list[DependencyItem] = Field(max_length=MAX_DEPENDENCIES)

    @model_validator(mode="before")
    @classmethod
    def _reject_legacy_axes(cls, value: object) -> object:
        """Reject model output that still uses the retired dual-axis fields."""
        if isinstance(value, dict) and {"domain_codes", "situation_codes"} & value.keys():
            raise ValueError("legacy domain/situation output is rejected; use category_codes")
        return value


def _restrict_codes(schema: JsonObject, codes: tuple[str, ...]) -> None:
    """Offer ``codes`` as the enum of each vote's code; an empty vocabulary allows no votes (an empty enum is invalid)."""
    if not codes:
        _object_property(schema, "category_codes")["maxItems"] = 0
        return
    _object_property(_definition(schema, "CategoryVote"), "code")["enum"] = [*codes]


def _object_property(node: JsonObject, name: str) -> JsonObject:
    """Return the object schema of property ``name`` of ``node``; the generated schema always has one."""
    properties = node["properties"]
    if not isinstance(properties, dict):
        raise ValueError("generated schema has no properties object")
    child = properties[name]
    if not isinstance(child, dict):
        raise ValueError(f"generated schema property {name} is not an object")
    return child


def _definition(schema: JsonObject, name: str) -> JsonObject:
    """Return the object definition ``name`` under ``$defs``; the generated schema always has one."""
    defs = schema.get("$defs")
    if not isinstance(defs, dict):
        raise ValueError("generated schema has no $defs object")
    node = defs[name]
    if not isinstance(node, dict):
        raise ValueError(f"generated schema definition {name} is not an object")
    return node


def build_json_schema(taxonomy: Taxonomy) -> JsonSchema:
    """Return the JSON schema for ``response_format``: the vocabulary as vote code enums, and the codes always answered.

    The codes are required in the schema the model sees, so the model always answers the field; an empty list is a
    valid answer. The parser still accepts a missing field as an empty list.
    """
    schema = TypeAdapter(JsonSchema).validate_python(PageExtraction.model_json_schema())
    _restrict_codes(schema, taxonomy.category_codes)
    _require(schema, "category_codes")
    return schema


def _require(schema: JsonObject, name: str) -> None:
    """Add ``name`` to the top-level required fields of ``schema``, once."""
    required = schema.get("required")
    if not isinstance(required, list):
        raise ValueError("generated schema has no required list")
    if name not in required:
        required.append(name)
