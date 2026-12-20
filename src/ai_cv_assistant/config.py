"""Application settings for the AI CV Assistant."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Environment-backed application settings."""

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    openai_timeout_seconds: float = Field(default=30.0, alias="OPENAI_TIMEOUT_SECONDS", gt=0)
    openai_max_retries: int = Field(default=2, alias="OPENAI_MAX_RETRIES", ge=0)
    retries: int = Field(default=1, alias="RETRIES", ge=0)
    grounding_review_model: str | None = Field(
        default=None,
        alias="GROUNDING_REVIEW_MODEL",
    )
    prompt_telemetry_enabled: bool = Field(default=False, alias="PROMPT_TELEMETRY_ENABLED")
    prompt_token_estimate_chars_per_token: float = Field(
        default=4.0,
        alias="PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN",
        gt=0,
    )
    data_dir: Path = Field(default=Path("data"), alias="DATA_DIR")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        alias="EMBEDDING_MODEL",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )


__all__ = ["AppSettings"]
