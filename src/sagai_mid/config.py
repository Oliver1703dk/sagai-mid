from __future__ import annotations

import logging
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: SecretStr
    openai_model: str = "gpt-4o"
    openai_base_url: str | None = None
    grok_api_key: SecretStr | None = None
    llm_temperature: float = 0.0
    llm_max_retries: int = 3
    llm_request_timeout: float = 30.0
    reasoning_effort: str = "low"
    ensemble_runs: int = 3
    safeguard_confidence_threshold: float = 0.7
    cache_enabled: bool = True
    log_level: str = "INFO"
    metrics_enabled: bool = True
    metrics_buffer_size: int = 1000


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton settings instance."""
    return Settings()  # type: ignore[call-arg]


def configure_logging(settings: Settings | None = None) -> None:
    """Configure root logger from settings."""
    s = settings or get_settings()
    logging.basicConfig(
        level=getattr(logging, s.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
