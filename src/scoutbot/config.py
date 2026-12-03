"""Settings read from .env with pydantic-settings."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMsSettings(BaseSettings):
    """LLM provider settings, read from .env."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    anthropic_api_key: SecretStr
    anthropic_model: str = "claude-haiku-4-5"


class PostgresSettings(BaseSettings):
    """Database settings, read from .env (same values compose.yaml uses)."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "scoutbot"
    postgres_password: SecretStr
    postgres_db: str = "scoutbot"
