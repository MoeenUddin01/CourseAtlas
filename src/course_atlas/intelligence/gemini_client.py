"""Gemini client initialization and communication using the official google-genai SDK.

Supports structured output generation using Pydantic models.
Never exposes credentials in logs or error messages.
"""

from typing import Any

from google import genai
from google.genai import types

from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger
from course_atlas.intelligence.classification_models import GeminiBatchResponse

logger = get_logger(__name__)


class GeminiConfigurationError(Exception):
    """Raised when Gemini credentials or settings are missing or invalid."""


class GeminiAPIError(Exception):
    """Raised when an API request to Gemini fails."""


def get_gemini_client(settings: Settings | None = None) -> genai.Client:
    """Create and return a configured Gemini client.

    Args:
        settings: Application settings containing gemini_api_key.

    Returns:
        genai.Client: Official Google Gemini client.

    Raises:
        GeminiConfigurationError: If GEMINI_API_KEY is not configured.
    """
    cfg = settings or get_settings()

    if not cfg.gemini_api_key or not cfg.gemini_api_key.get_secret_value().strip():
        raise GeminiConfigurationError(
            "Gemini API key is missing. Please set the GEMINI_API_KEY environment variable "
            "or specify it in your .env file."
        )

    # Initialize official Google GenAI Client with secret key and v1beta API version
    # (v1beta enables system_instruction and structured JSON schema features)
    client = genai.Client(
        api_key=cfg.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    return client


def classify_folders_with_gemini(
    folder_names: list[str],
    system_instruction: str,
    user_prompt: str,
    client: Any | None = None,
    settings: Settings | None = None,
) -> GeminiBatchResponse:
    """Send folder names to Gemini for structured JSON classification.

    Requirements:
    - Never receives or sends URLs.
    - Uses official google-genai structured output with GeminiBatchResponse.
    - Handles transient errors with limited retries.

    Args:
        folder_names: List of folder names to classify.
        system_instruction: System prompt containing taxonomy rules.
        user_prompt: User prompt containing list of names.
        client: Optional custom or mocked genai.Client.
        settings: Application settings.

    Returns:
        GeminiBatchResponse: Validated structured classifications.

    Raises:
        GeminiConfigurationError: If API key is not configured.
        GeminiAPIError: If API call fails or produces an unparseable response.
    """
    if not folder_names:
        return GeminiBatchResponse(classifications=[])

    cfg = settings or get_settings()
    genai_client = client or get_gemini_client(cfg)

    logger.info(
        "Requesting Gemini classification for %d folder names using model %s",
        len(folder_names),
        cfg.gemini_model,
    )

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=GeminiBatchResponse,
        temperature=0.1,  # Low temperature for deterministic classification
    )

    # Limited retry loop for transient network or rate-limit issues
    max_attempts = 2
    last_err: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = genai_client.models.generate_content(
                model=cfg.gemini_model,
                contents=user_prompt,
                config=config,
            )

            # Check if SDK already parsed structured response into parsed attribute
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, GeminiBatchResponse):
                return parsed

            # If returned as raw text JSON, parse with Pydantic
            raw_text = getattr(response, "text", None)
            if raw_text:
                return GeminiBatchResponse.model_validate_json(raw_text)

            raise GeminiAPIError("Received empty or malformed content response from Gemini API.")

        except GeminiConfigurationError, GeminiAPIError:
            raise
        except Exception as err:
            last_err = err
            logger.warning(
                "Gemini API request attempt %d/%d failed: %s",
                attempt,
                max_attempts,
                err.__class__.__name__,
            )

    msg = f"Gemini API request failed after {max_attempts} attempts: {last_err}"
    raise GeminiAPIError(msg) from last_err
