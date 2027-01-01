"""Settings of the naming run: the naming model and its own request timeout (D1, step 8)."""

from __future__ import annotations

from pydantic import Field

from discovery_ingest.llm_settings import LlmSettings

DEFAULT_ITEM_NAME_MODEL = "@cf/openai/gpt-oss-120b"
DEFAULT_ITEM_NAME_TIMEOUT_SECONDS = 240.0


class ItemNameSettings(LlmSettings):
    """Workers AI credentials for the naming run; the reasoning model needs a longer timeout than the drain."""

    item_name_model: str = Field(default=DEFAULT_ITEM_NAME_MODEL, min_length=1, validation_alias="ITEM_NAME_MODEL")
    llm_request_timeout_seconds: float = Field(
        default=DEFAULT_ITEM_NAME_TIMEOUT_SECONDS, gt=0, validation_alias="ITEM_NAME_TIMEOUT_SECONDS"
    )


DEFAULT_ITEM_DESCRIBE_MODEL = "@cf/openai/gpt-oss-120b"


class ItemDescribeSettings(LlmSettings):
    """Workers AI credentials for the description run: its model and its own request timeout (D3a, step 4)."""

    item_describe_model: str = Field(
        default=DEFAULT_ITEM_DESCRIBE_MODEL, min_length=1, validation_alias="ITEM_DESCRIBE_MODEL"
    )
    llm_request_timeout_seconds: float = Field(
        default=DEFAULT_ITEM_NAME_TIMEOUT_SECONDS, gt=0, validation_alias="ITEM_DESCRIBE_TIMEOUT_SECONDS"
    )
