"""Tests for Phase 2 Website Directory Scanner."""

import httpx
import pytest

from course_atlas.main import main
from course_atlas.scanner.fetcher import (
    ContentSizeExceededError,
    FetchError,
    InvalidURLError,
    NonHtmlContentError,
    fetch_page,
    validate_url,
)
from course_atlas.scanner.models import EntryType
from course_atlas.scanner.parser import parse_directory_html

# Sample HTML Fixtures

APACHE_TABLE_HTML = """<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 3.2 Final//EN">
<html>
 <head>
  <title>Index of /courses</title>
 </head>
 <body>
<h1>Index of /courses</h1>
  <table>
   <tr>
     <th><a href="?C=N;O=D">Name</a></th>
     <th><a href="?C=M;O=A">Last modified</a></th>
     <th><a href="?C=S;O=A">Size</a></th>
   </tr>
   <tr><th colspan="3"><hr></th></tr>
   <tr>
     <td><a href="/">Parent Directory</a></td>
     <td>&nbsp;</td>
     <td align="right">  - </td>
   </tr>
   <tr>
     <td><a href="python-fundamentals/">python-fundamentals/</a></td>
     <td align="right">2024-03-10 14:22</td>
     <td align="right">-</td>
   </tr>
   <tr>
     <td><a href="machine-learning-101/">machine-learning-101/</a></td>
     <td align="right">2024-03-11 09:15</td>
     <td align="right">-</td>
   </tr>
   <tr>
     <td><a href="syllabus.pdf">syllabus.pdf</a></td>
     <td align="right">2024-03-01 10:00</td>
     <td align="right">1.2M</td>
   </tr>
   <tr>
     <td><a href="notes">notes</a></td>
     <td align="right">2024-03-02 11:00</td>
     <td align="right">45K</td>
   </tr>
   <tr><th colspan="3"><hr></th></tr>
</table>
</body></html>
"""

NGINX_PRE_HTML = """<html>
<head><title>Index of /materials/</title></head>
<body>
<h1>Index of /materials/</h1><hr><pre><a href="../">../</a>
<a href="deep-learning/">deep-learning/</a>      15-Jan-2024 10:30        -
<a href="data-structures.zip">data-structures.zip</a> 12-Feb-2024 14:15    25.4M
<a href="readme">readme</a>              10-Mar-2024 08:00     1024
</pre><hr></body>
</html>
"""

UNSUPPORTED_HTML = """<!DOCTYPE html>
<html>
<head><title>Welcome to Example Company</title></head>
<body>
  <h1>Welcome</h1>
  <p>This is a standard homepage, not a directory listing.</p>
  <a href="/about">About Us</a>
  <a href="/contact">Contact</a>
</body>
</html>
"""


# 1. URL Validation Tests


def test_validate_url_valid():
    assert validate_url("http://example.com/courses/") == "http://example.com/courses/"
    assert validate_url("https://example.com/path") == "https://example.com/path"
    assert validate_url("  https://example.com/  ") == "https://example.com/"


def test_validate_url_invalid():
    with pytest.raises(InvalidURLError, match="URL must be provided"):
        validate_url("")

    with pytest.raises(InvalidURLError, match="Unsupported scheme"):
        validate_url("file:///etc/passwd")

    with pytest.raises(InvalidURLError, match="Unsupported scheme"):
        validate_url("ftp://ftp.example.com/files")

    with pytest.raises(InvalidURLError, match="Invalid URL"):
        validate_url("not-a-valid-url")


# 2. HTTP Fetching & Error Handling Tests


def test_fetch_page_success(monkeypatch: pytest.MonkeyPatch):
    """Test successful fetching of HTML content."""
    fake_url = "https://example.com/courses/"
    fake_html = "<html><head><title>Index of /courses</title></head></html>"

    def fake_stream(self, method, url, **kwargs):
        class FakeResponse:
            def __init__(self):
                self.headers = {"content-type": "text/html; charset=utf-8"}
                self.encoding = "utf-8"
                self.url = httpx.URL(fake_url)

            def raise_for_status(self):
                pass

            def iter_bytes(self):
                yield fake_html.encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "stream", fake_stream)

    html, resolved_url = fetch_page(fake_url)
    assert "Index of /courses" in html
    assert resolved_url == fake_url


def test_fetch_page_non_html_content_rejected(monkeypatch: pytest.MonkeyPatch):
    """Verify that binary or non-HTML responses (e.g. application/pdf) are rejected."""
    fake_url = "https://example.com/courses/file.pdf"

    def fake_stream(self, method, url, **kwargs):
        class FakeResponse:
            def __init__(self):
                self.headers = {"content-type": "application/pdf"}
                self.encoding = None
                self.url = httpx.URL(fake_url)

            def raise_for_status(self):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "stream", fake_stream)

    with pytest.raises(NonHtmlContentError, match="Expected HTML response"):
        fetch_page(fake_url)


def test_fetch_page_size_limit_exceeded(monkeypatch: pytest.MonkeyPatch):
    """Verify that responses exceeding the size limit trigger ContentSizeExceededError."""
    fake_url = "https://example.com/courses/"

    def fake_stream(self, method, url, **kwargs):
        class FakeResponse:
            def __init__(self):
                self.headers = {"content-type": "text/html", "content-length": "2000000"}
                self.encoding = "utf-8"
                self.url = httpx.URL(fake_url)

            def raise_for_status(self):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "stream", fake_stream)

    with pytest.raises(ContentSizeExceededError, match="exceeds limit"):
        fetch_page(fake_url, max_response_bytes=1000)


def test_fetch_page_http_error(monkeypatch: pytest.MonkeyPatch):
    """Verify handling of HTTP errors (e.g. 404 Not Found)."""
    fake_url = "https://example.com/courses/"

    def fake_stream(self, method, url, **kwargs):
        class FakeResponse:
            def raise_for_status(self):
                req = httpx.Request("GET", fake_url)
                resp = httpx.Response(404, request=req)
                raise httpx.HTTPStatusError("404 Not Found", request=req, response=resp)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "stream", fake_stream)

    with pytest.raises(FetchError, match="HTTP error 404"):
        fetch_page(fake_url)


def test_fetch_page_connection_error(monkeypatch: pytest.MonkeyPatch):
    """Verify handling of connection/DNS failure."""
    fake_url = "https://nonexistent-host.invalid/courses/"

    def fake_stream(self, method, url, **kwargs):
        req = httpx.Request("GET", fake_url)
        raise httpx.ConnectError("DNS resolution failed", request=req)

    monkeypatch.setattr(httpx.Client, "stream", fake_stream)

    with pytest.raises(FetchError, match="Failed to connect to host"):
        fetch_page(fake_url)


# 3. HTML Directory Listing Parsing Tests


def test_parse_apache_directory_table():
    """Verify parsing of an Apache table-style directory listing."""
    base_url = "https://example.com/courses/"
    result = parse_directory_html(APACHE_TABLE_HTML, base_url)

    assert result.is_directory_listing is True
    assert result.total_entries == 4
    assert result.total_directories == 2
    assert result.total_files == 1
    assert result.total_unknown == 1

    # Check entries and URL preservation
    dir_entry1 = result.entries[0]
    assert dir_entry1.name == "python-fundamentals/"
    assert dir_entry1.original_href == "python-fundamentals/"
    assert dir_entry1.resolved_url == "https://example.com/courses/python-fundamentals/"
    assert dir_entry1.entry_type == EntryType.DIRECTORY

    file_entry = result.entries[2]
    assert file_entry.name == "syllabus.pdf"
    assert file_entry.original_href == "syllabus.pdf"
    assert file_entry.resolved_url == "https://example.com/courses/syllabus.pdf"
    assert file_entry.entry_type == EntryType.FILE
    assert file_entry.size == "1.2M"

    unknown_entry = result.entries[3]
    assert unknown_entry.name == "notes"
    assert unknown_entry.original_href == "notes"
    assert unknown_entry.resolved_url == "https://example.com/courses/notes"
    assert unknown_entry.entry_type == EntryType.UNKNOWN


def test_parse_nginx_pre_listing():
    """Verify parsing of an Nginx-style <pre> autoindex page."""
    base_url = "https://example.com/materials/"
    result = parse_directory_html(NGINX_PRE_HTML, base_url)

    assert result.is_directory_listing is True
    assert result.total_entries == 3
    assert result.total_directories == 1
    assert result.total_files == 1
    assert result.total_unknown == 1

    d_entry = result.entries[0]
    assert d_entry.name == "deep-learning/"
    assert d_entry.original_href == "deep-learning/"
    assert d_entry.resolved_url == "https://example.com/materials/deep-learning/"
    assert d_entry.entry_type == EntryType.DIRECTORY

    zip_entry = result.entries[1]
    assert zip_entry.name == "data-structures.zip"
    assert zip_entry.original_href == "data-structures.zip"
    assert zip_entry.resolved_url == "https://example.com/materials/data-structures.zip"
    assert zip_entry.entry_type == EntryType.FILE
    assert zip_entry.size == "25.4M"


def test_parse_empty_and_unsupported_page():
    """Verify behavior on empty HTML and non-directory pages."""
    empty_result = parse_directory_html("", "https://example.com/")
    assert empty_result.is_directory_listing is False
    assert empty_result.total_entries == 0

    unsupported_result = parse_directory_html(UNSUPPORTED_HTML, "https://example.com/")
    assert unsupported_result.is_directory_listing is False
    assert unsupported_result.total_entries == 0
    expected_msg = "The page did not match a recognized directory listing structure."
    assert unsupported_result.message == expected_msg


# 4. Strict Requirement Test: Never follow discovered links


def test_strict_never_requests_discovered_folder_links(monkeypatch: pytest.MonkeyPatch):
    """Explicitly prove only the supplied URL is requested and links are NEVER followed."""
    requested_urls: list[str] = []
    initial_target_url = "https://example.com/courses/"

    def tracked_stream(self, method, url, **kwargs):
        requested_urls.append(str(url))

        class FakeResponse:
            def __init__(self):
                self.headers = {"content-type": "text/html"}
                self.encoding = "utf-8"
                self.url = httpx.URL(initial_target_url)

            def raise_for_status(self):
                pass

            def iter_bytes(self):
                yield APACHE_TABLE_HTML.encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "stream", tracked_stream)

    from course_atlas.scanner import scan_directory

    scan_result = scan_directory(initial_target_url)

    # Prove that entries were discovered
    assert scan_result.total_directories == 2
    discovered_folder_urls = [
        e.resolved_url for e in scan_result.entries if e.entry_type == EntryType.DIRECTORY
    ]
    assert "https://example.com/courses/python-fundamentals/" in discovered_folder_urls
    assert "https://example.com/courses/machine-learning-101/" in discovered_folder_urls

    # PROOF: Only the initial target URL was requested. Discovered folders were never requested!
    assert requested_urls == [initial_target_url]
    for folder_url in discovered_folder_urls:
        assert folder_url not in requested_urls


def test_cli_run_scanner(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch):
    """Test CLI invocation with --url argument."""
    target_url = "https://example.com/courses/"

    def mock_fetch(url, **kwargs):
        return APACHE_TABLE_HTML, target_url

    monkeypatch.setattr("course_atlas.scanner.fetch_page", mock_fetch)

    exit_code = main(["--url", target_url])
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "Scanning: https://example.com/courses/" in captured.out
    assert "Total Visible Entries       : 4" in captured.out
    assert "Total Directories       : 2" in captured.out
    assert "Total Files             : 1" in captured.out
    assert "python-fundamentals/" in captured.out
    assert "No folders were entered or followed." in captured.out
