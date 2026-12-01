from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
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

    # Gemini AI Classification settings
    # Accepts GEMINI_API_KEY directly or with COURSE_ATLAS_ prefix
    gemini_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "GEMINI_API_KEY",
            "COURSE_ATLAS_GEMINI_API_KEY",
            "COURSE_ATLAS_LLM_API_KEY",
        ),
        description="Google Gemini API Key.",
    )
    # Accepts GEMINI_MODEL directly or with COURSE_ATLAS_ prefix
    gemini_model: str = Field(
        default="gemini-2.5-flash-lite",
        validation_alias=AliasChoices(
            "GEMINI_MODEL",
            "COURSE_ATLAS_GEMINI_MODEL",
        ),
        description="Gemini model name to use for course classification.",
    )
    gemini_timeout_seconds: float = Field(
        default=30.0,
        description="Timeout in seconds for Gemini API requests.",
    )
    classification_batch_size: int = Field(
        default=10,
        description="Batch size for classification to optimize cost and tokens.",
    )

    # Catalog & Export settings
    output_dir: Path = Field(
        default=Path("output"),
        description="Base directory where timestamped catalog exports are saved.",
    )
    review_confidence_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum confidence score below which records are flagged for review.",
    )

    @property
    def llm_api_key(self) -> SecretStr | None:
        """Backward-compatible accessor for gemini_api_key."""
        return self.gemini_api_key


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton instance of Settings."""
    return Settings()
