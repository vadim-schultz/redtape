"""The resolution model variable: ``RESOLVE_LLM_MODEL``; unset or blank means the worker abstains on every packet."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ResolveSettings(BaseSettings):
    """Read the one variable that selects the resolution model from the process environment."""

    model_config = SettingsConfigDict(extra="ignore")

    resolve_llm_model: str = Field(default="", validation_alias="RESOLVE_LLM_MODEL")

    @property
    def model(self) -> str | None:
        """Return the Workers AI model id, or ``None`` when ``RESOLVE_LLM_MODEL`` is unset or blank."""
        return self.resolve_llm_model.strip() or None


def load_resolve_settings() -> ResolveSettings:
    """Read the resolution settings from the environment."""
    return ResolveSettings()
