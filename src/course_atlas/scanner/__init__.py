"""Scanner package for CourseAtlas.

Provides URL validation, HTTP fetching, and HTML directory listing parsing.
Strictly requests ONLY the user-provided URL without following discovered links.
"""

from course_atlas.scanner.fetcher import (
    ContentSizeExceededError,
    FetchError,
    InvalidURLError,
    NonHtmlContentError,
    fetch_page,
    validate_url,
)
from course_atlas.scanner.models import DirectoryEntry, EntryType, ScanResult
from course_atlas.scanner.parser import parse_directory_html


def scan_directory(
    url: str,
    timeout_seconds: float = 15.0,
    max_response_bytes: int = 10 * 1024 * 1024,
    user_agent: str = "CourseAtlas/0.1.0 (+https://github.com/moeen/CourseAtlas)",
) -> ScanResult:
    """Scan a single website directory URL and parse visible entries.

    CRITICAL RESTRICTION: Requests ONLY the single supplied URL.
    Never enters discovered directories, downloads files, or crawls recursively.

    Args:
        url: The user-supplied website URL.
        timeout_seconds: Request timeout in seconds.
        max_response_bytes: Max response size in bytes.
        user_agent: User-Agent header value.

    Returns:
        ScanResult: Discovered entries with original names and URLs preserved.
    """
    html_content, final_url = fetch_page(
        url=url,
        timeout_seconds=timeout_seconds,
        max_response_bytes=max_response_bytes,
        user_agent=user_agent,
    )
    return parse_directory_html(html_content=html_content, base_url=final_url)


__all__ = [
    "ContentSizeExceededError",
    "DirectoryEntry",
    "EntryType",
    "FetchError",
    "InvalidURLError",
    "NonHtmlContentError",
    "ScanResult",
    "fetch_page",
    "parse_directory_html",
    "scan_directory",
    "validate_url",
]
