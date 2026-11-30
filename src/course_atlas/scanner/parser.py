"""HTML parser module for directory listing formats.

Supports:
- Apache-style directory listings (table or pre formatted)
- Nginx-style autoindex listings (<pre> formatted)
- Simple HTML directory listings with links

Strictly preserves original names and original href attributes, resolving
absolute URLs without requesting any discovered links.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from course_atlas.core.logging import get_logger
from course_atlas.scanner.models import DirectoryEntry, EntryType, ScanResult

logger = get_logger(__name__)

# Known navigation / parent directory links to skip
IGNORE_LINK_TEXTS = {
    "parent directory",
    "../",
    "..",
    "[to parent directory]",
    "name",
    "last modified",
    "size",
    "description",
}

# Common file extensions for reliable file detection
KNOWN_FILE_EXTENSIONS = {
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".bz2",
    ".7z",
    ".rar",
    ".mp4",
    ".mkv",
    ".avi",
    ".mov",
    ".mp3",
    ".wav",
    ".flac",
    ".txt",
    ".md",
    ".py",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".html",
    ".htm",
    ".css",
    ".js",
    ".json",
    ".xml",
    ".csv",
    ".tsv",
    ".iso",
    ".img",
    ".docx",
    ".xlsx",
    ".pptx",
    ".epub",
    ".mobi",
}


def _is_navigation_link(href: str, text: str) -> bool:
    """Check if a link is just navigation, sorting, or parent directory."""
    clean_text = text.strip().lower()
    clean_href = href.strip().lower()

    if clean_text in IGNORE_LINK_TEXTS:
        return True
    if clean_href in ("../", "..", "/", "#"):
        return True
    if clean_href.startswith("?") or clean_href.startswith("#"):
        # Sorting column link (e.g. ?C=N;O=D)
        return True
    if "javascript:" in clean_href or "mailto:" in clean_href:
        return True

    return False


def _detect_entry_type(href: str, name: str, icon_alt: str | None = None) -> EntryType:
    """Determine whether an entry is a directory, file, or unknown using HTML evidence."""
    # 1. Trailing slash in href or display name is strong directory evidence
    if href.rstrip().endswith("/") or name.rstrip().endswith("/"):
        return EntryType.DIRECTORY

    # 2. Icon alt attribute evidence (e.g. alt="[DIR]" or alt="[   ]")
    if icon_alt:
        alt_upper = icon_alt.strip().upper()
        if alt_upper in ("[DIR]", "DIR", "[DIRECTORY]", "DIRECTORY"):
            return EntryType.DIRECTORY
        if alt_upper in ("[TXT]", "[IMG]", "[VID]", "[SND]", "[ARC]", "[BIN]", "FILE"):
            return EntryType.FILE

    # 3. Known file extension check
    # Strip any query parameters or fragments before checking extension
    path_only = href.split("?")[0].split("#")[0].lower()
    for ext in KNOWN_FILE_EXTENSIONS:
        if path_only.endswith(ext):
            return EntryType.FILE

    return EntryType.UNKNOWN


def _parse_apache_table(soup: BeautifulSoup, base_url: str) -> list[DirectoryEntry]:
    """Parse Apache modern table-style directory listing."""
    entries: list[DirectoryEntry] = []
    tables = soup.find_all("table")

    for table in tables:
        rows = table.find_all("tr")
        for row in rows:
            # Find <a> tags inside row
            link = row.find("a")
            if not link or not isinstance(link, Tag):
                continue

            href = link.get("href", "").strip()
            name = link.get_text(strip=True)

            if not href or _is_navigation_link(href, name):
                continue

            # Look for icon alt in the row
            icon_img = row.find("img")
            icon_alt = icon_img.get("alt") if icon_img and isinstance(icon_img, Tag) else None

            # Detect metadata from other table columns if present
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            size = None
            modified = None
            if len(cols) >= 3:
                # Typically cols are: [Icon, Name, Last modified, Size, Description]
                # or [Name, Last modified, Size]
                for col in cols:
                    # Match dates like 2024-01-15 or 15-Jan-2024
                    if re.search(r"\d{4}-\d{2}-\d{2}|\d{2}-[A-Za-z]{3}-\d{4}", col):
                        modified = col
                    elif re.search(r"^\d+(\.\d+)?[KMGTPkmgtp]?$|^-$", col) and col != "-":
                        size = col

            entry_type = _detect_entry_type(href, name, icon_alt)
            resolved = urljoin(base_url, href)

            entries.append(
                DirectoryEntry(
                    name=name,
                    original_href=href,
                    resolved_url=resolved,
                    entry_type=entry_type,
                    size=size,
                    modified_date=modified,
                )
            )

    return entries


def _parse_pre_listing(soup: BeautifulSoup, base_url: str) -> list[DirectoryEntry]:
    """Parse Apache / Nginx <pre> formatted directory listings."""
    entries: list[DirectoryEntry] = []
    pre_tags = soup.find_all("pre")

    for pre in pre_tags:
        links = pre.find_all("a")
        if not links:
            continue

        pre_text = pre.get_text()
        lines = pre_text.splitlines()

        for link in links:
            if not isinstance(link, Tag):
                continue
            href = link.get("href", "").strip()
            name = link.get_text(strip=True)

            if not href or _is_navigation_link(href, name):
                continue

            # Check for icon alt preceding the link
            prev_sibling = link.find_previous_sibling("img")
            icon_alt = (
                prev_sibling.get("alt") if prev_sibling and isinstance(prev_sibling, Tag) else None
            )

            # Attempt to find date and size on the line matching this entry
            size = None
            modified = None
            date_pattern = (
                r"(\d{2}-[A-Za-z]{3}-\d{4}\s+\d{2}:\d{2}|\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})"
            )
            for line in lines:
                if name in line:
                    date_match = re.search(date_pattern, line)
                    if date_match:
                        modified = date_match.group(1).strip()
                    size_match = re.search(r"\s+(\d+(?:\.\d+)?[KMGTPkmgtp]?|-)\s*$", line)
                    if size_match and size_match.group(1) != "-":
                        size = size_match.group(1).strip()
                    break

            entry_type = _detect_entry_type(href, name, icon_alt)
            resolved = urljoin(base_url, href)

            entries.append(
                DirectoryEntry(
                    name=name,
                    original_href=href,
                    resolved_url=resolved,
                    entry_type=entry_type,
                    size=size,
                    modified_date=modified,
                )
            )

    return entries


def _parse_generic_listing(soup: BeautifulSoup, base_url: str) -> list[DirectoryEntry]:
    """Fallback parser for simple HTML pages containing lists of links."""
    entries: list[DirectoryEntry] = []
    all_links = soup.find_all("a")

    for link in all_links:
        if not isinstance(link, Tag):
            continue
        href = link.get("href", "").strip()
        name = link.get_text(strip=True)

        if not href or _is_navigation_link(href, name):
            continue

        entry_type = _detect_entry_type(href, name)
        resolved = urljoin(base_url, href)

        entries.append(
            DirectoryEntry(
                name=name,
                original_href=href,
                resolved_url=resolved,
                entry_type=entry_type,
            )
        )

    return entries


def _is_directory_listing_page(soup: BeautifulSoup) -> bool:
    """Determine whether the parsed HTML appears to be an auto-generated directory listing."""
    title = soup.find("title")
    title_text = title.get_text().lower() if title else ""

    h1 = soup.find("h1")
    h1_text = h1.get_text().lower() if h1 else ""

    # Common index headings: "Index of /...", "Directory listing for /..."
    indicators = ("index of", "directory listing", "directory index")
    for ind in indicators:
        if ind in title_text or ind in h1_text:
            return True

    # Nginx / Apache standard structure: a table or pre with directory links
    page_text = soup.get_text().lower()
    has_nav = "parent directory" in page_text or "../" in page_text
    if soup.find("table") and (has_nav or "last modified" in page_text):
        return True

    if soup.find("pre") and has_nav:
        return True

    return False


def parse_directory_html(html_content: str, base_url: str) -> ScanResult:
    """Parse HTML content to extract visible directory entries.

    Args:
        html_content: Raw HTML text of the page.
        base_url: The URL of the requested page (for resolving relative links).

    Returns:
        ScanResult: Model containing recognized entries and metadata.
    """
    if not html_content or not html_content.strip():
        return ScanResult(
            url=base_url,
            is_directory_listing=False,
            entries=[],
            message="Empty HTML content received.",
        )

    soup = BeautifulSoup(html_content, "html.parser")
    is_listing = _is_directory_listing_page(soup)

    entries: list[DirectoryEntry] = []

    # Priority 1: Table format (e.g. Apache modern tables)
    if soup.find("table"):
        entries = _parse_apache_table(soup, base_url)

    # Priority 2: Preformatted listing (e.g. Nginx, classic Apache)
    if not entries and soup.find("pre"):
        entries = _parse_pre_listing(soup, base_url)

    # Priority 3: Fallback generic links if identified as a directory listing or has links
    if not entries and is_listing:
        entries = _parse_generic_listing(soup, base_url)

    message = None
    if not is_listing and not entries:
        message = "The page did not match a recognized directory listing structure."
    elif not entries:
        message = "Directory listing recognized, but no visible entries were found."

    logger.info(
        "Parsed %s: is_listing=%s, total_entries=%d",
        base_url,
        is_listing,
        len(entries),
    )

    return ScanResult(
        url=base_url,
        is_directory_listing=is_listing or len(entries) > 0,
        entries=entries,
        message=message,
    )
