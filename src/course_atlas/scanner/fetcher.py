"""HTTP fetching module for CourseAtlas scanner.

Strictly fetches only the single user-provided URL and never crawls or follows
links found on the page.
"""

from urllib.parse import urlparse

import httpx

from course_atlas.core.logging import get_logger

logger = get_logger(__name__)


class FetchError(Exception):
    """Base exception for errors during page fetching."""


class InvalidURLError(FetchError):
    """Raised when the provided URL is malformed or uses an unsupported scheme."""


class ContentSizeExceededError(FetchError):
    """Raised when the remote response exceeds the maximum allowed byte size."""


class NonHtmlContentError(FetchError):
    """Raised when the server response is not an HTML document."""


def validate_url(url: str) -> str:
    """Validate that the supplied URL is well-formed with an http or https scheme.

    Args:
        url: URL string provided by user.

    Returns:
        The validated URL string (trimmed).

    Raises:
        InvalidURLError: If the URL is empty, invalid, or has an unsupported scheme.
    """
    if not url or not isinstance(url, str):
        raise InvalidURLError("A URL must be provided.")

    clean_url = url.strip()
    parsed = urlparse(clean_url)

    if not parsed.scheme:
        raise InvalidURLError(
            f"Invalid URL '{clean_url}'. A URL scheme (e.g. 'https://') is required."
        )

    if parsed.scheme.lower() not in ("http", "https"):
        raise InvalidURLError(
            f"Unsupported scheme '{parsed.scheme}'. Only 'http://' and 'https://' are supported."
        )

    if not parsed.netloc:
        raise InvalidURLError(
            f"Invalid URL '{clean_url}'. A network host (e.g. 'example.com') is required."
        )

    return clean_url


def fetch_page(
    url: str,
    timeout_seconds: float = 15.0,
    max_response_bytes: int = 10 * 1024 * 1024,
    user_agent: str = "CourseAtlas/0.1.0 (+https://github.com/moeen/CourseAtlas)",
) -> tuple[str, str]:
    """Fetch the HTML content for ONLY the supplied URL.

    Requirements:
    - Never follows or fetches links contained within the page.
    - Follows safe HTTP redirects for the requested endpoint itself.
    - Validates content-type is HTML before downloading/returning.
    - Enforces maximum response body size limits.

    Args:
        url: Validated URL to request.
        timeout_seconds: Timeout for connection and reading.
        max_response_bytes: Maximum response size limit in bytes.
        user_agent: User-Agent string to include in request headers.

    Returns:
        tuple[str, str]: (html_text, final_resolved_url)

    Raises:
        InvalidURLError: If URL validation fails.
        ContentSizeExceededError: If response body exceeds size limit.
        NonHtmlContentError: If response content-type is not HTML.
        FetchError: If network connection, DNS, timeout, or HTTP error occurs.
    """
    valid_url = validate_url(url)

    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    logger.info("Fetching target URL: %s", valid_url)

    try:
        # Use stream to check content length and prevent downloading huge payloads
        with httpx.Client(
            follow_redirects=True,
            timeout=timeout_seconds,
            headers=headers,
        ) as client:
            with client.stream("GET", valid_url) as response:
                response.raise_for_status()

                # Verify content type
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                    raise NonHtmlContentError(
                        f"Expected HTML response, but received '{content_type}' from {valid_url}."
                    )

                # Check Content-Length header if reported
                content_length_header = response.headers.get("content-length")
                if content_length_header and content_length_header.isdigit():
                    if int(content_length_header) > max_response_bytes:
                        raise ContentSizeExceededError(
                            f"Response size ({content_length_header} bytes) exceeds limit "
                            f"of {max_response_bytes} bytes."
                        )

                # Read body while enforcing max size limit
                chunks: list[bytes] = []
                bytes_received = 0
                for chunk in response.iter_bytes():
                    bytes_received += len(chunk)
                    if bytes_received > max_response_bytes:
                        raise ContentSizeExceededError(
                            f"Response stream exceeded size limit of {max_response_bytes} bytes."
                        )
                    chunks.append(chunk)

                encoding = response.encoding or "utf-8"
                html_text = b"".join(chunks).decode(encoding, errors="replace")
                final_url = str(response.url)
                logger.info(
                    "Successfully fetched %d bytes from %s (final URL: %s)",
                    bytes_received,
                    valid_url,
                    final_url,
                )
                return html_text, final_url

    except InvalidURLError, ContentSizeExceededError, NonHtmlContentError:
        raise
    except httpx.ConnectTimeout as err:
        msg = f"Connection timed out reaching {valid_url}: {err}"
        raise FetchError(msg) from err
    except httpx.ReadTimeout as err:
        raise FetchError(f"Read timed out receiving data from {valid_url}: {err}") from err
    except httpx.ConnectError as err:
        msg = f"Failed to connect to host (check DNS or network) for {valid_url}: {err}"
        raise FetchError(msg) from err
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        reason = err.response.reason_phrase
        raise FetchError(f"HTTP error {status} received from {valid_url}: {reason}") from err
    except httpx.RequestError as err:
        raise FetchError(f"Network request error for {valid_url}: {err}") from err
    except Exception as err:
        raise FetchError(f"Unexpected error while fetching {valid_url}: {err}") from err
