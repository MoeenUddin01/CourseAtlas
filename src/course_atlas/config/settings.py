from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_prefix="COURSE_ATLAS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(
        default="CourseAtlas",
        description="Name of the application.",
    )
    app_version: str = Field(
        default="0.1.0",
        description="Current application version.",
    )
    environment: Literal["development", "testing", "production"] = Field(
        default="development",
        description="Deployment/runtime environment.",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Logging level for standard output logging.",
    )
    categories_path: Path = Field(
        default=Path("config/categories.yaml"),
        description="Path to categories YAML definition file.",
    )

    # Scanner settings
    http_timeout_seconds: float = Field(
        default=15.0,
        description="Timeout in seconds for HTTP requests.",
    )
    max_response_bytes: int = Field(
        default=10 * 1024 * 1024,  # 10 MB limit
        description="Maximum allowed HTTP response body size in bytes.",
    )
    user_agent: str = Field(
        default="CourseAtlas/0.1.0 (+https://github.com/moeen/CourseAtlas)",
        description="User-Agent string header sent with HTTP requests.",
    )

    # Optional future setting for LLM API key; never hardcoded, not required to start
    llm_api_key: SecretStr | None = Field(
        default=None,
        description="Optional API key for future LLM integration.",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton instance of Settings."""
    return Settings()
