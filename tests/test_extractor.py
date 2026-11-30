"""Tests for Phase 3 Folder Extraction & Course Candidate Identification."""

import pytest

from course_atlas.extractor.heuristics import (
    determine_candidate_status,
    normalize_folder_name,
)
from course_atlas.extractor.models import CandidateStatus
from course_atlas.extractor.pipeline import extract_folders
from course_atlas.main import main
from course_atlas.scanner.models import DirectoryEntry, EntryType, ScanResult

# 1. Normalization & Heuristics Tests


def test_normalize_folder_name_spaces_and_url_encoded():
    """Verify normalization handles URL-encoded strings, slashes, and excess whitespace."""
    raw1 = "Python%20Complete%20Course/"
    assert normalize_folder_name(raw1) == "Python Complete Course"

    raw2 = "  Machine%20Learning%20101  /// "
    assert normalize_folder_name(raw2) == "Machine Learning 101"

    raw3 = "Data%20Science%20%26%20Analytics"
    assert normalize_folder_name(raw3) == "Data Science & Analytics"


def test_determine_candidate_status_possible_course():
    """Verify course indicator patterns map to CandidateStatus.POSSIBLE_COURSE."""
    assert determine_candidate_status("Python Complete Course") == CandidateStatus.POSSIBLE_COURSE
    assert determine_candidate_status("machine-learning-101/") == CandidateStatus.POSSIBLE_COURSE
    assert determine_candidate_status("Web Development Bootcamp") == CandidateStatus.POSSIBLE_COURSE
    assert (
        determine_candidate_status("Rust Crash Course for Beginners")
        == CandidateStatus.POSSIBLE_COURSE
    )
    assert determine_candidate_status("Java Tutorials/") == CandidateStatus.POSSIBLE_COURSE


def test_determine_candidate_status_organizational():
    """Verify structural/utility names map to CandidateStatus.ORGANIZATIONAL."""
    assert determine_candidate_status("Resources/") == CandidateStatus.ORGANIZATIONAL
    assert determine_candidate_status("resources") == CandidateStatus.ORGANIZATIONAL
    assert determine_candidate_status("assets/") == CandidateStatus.ORGANIZATIONAL
    assert determine_candidate_status("images") == CandidateStatus.ORGANIZATIONAL
    assert determine_candidate_status("static/") == CandidateStatus.ORGANIZATIONAL
    # Explicit requirement: A folder named Projects should not automatically be considered a course
    assert determine_candidate_status("Projects/") == CandidateStatus.ORGANIZATIONAL


def test_determine_candidate_status_unknown():
    """Verify that folders with unclear names map conservatively to CandidateStatus.UNKNOWN."""
    assert determine_candidate_status("notes/") == CandidateStatus.UNKNOWN
    assert determine_candidate_status("misc") == CandidateStatus.ORGANIZATIONAL
    assert determine_candidate_status("random_directory") == CandidateStatus.UNKNOWN
    assert determine_candidate_status("spring-2024") == CandidateStatus.UNKNOWN
    assert determine_candidate_status("") == CandidateStatus.UNKNOWN


# 2. Folder Extraction Pipeline Tests


def test_extract_folders_normal_and_preservation():
    """Verify extraction filters for directories and strictly preserves names, hrefs, and URLs."""
    scan_result = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="Python Complete Course/",
                original_href="Python%20Complete%20Course/",
                resolved_url="https://example.com/courses/Python%20Complete%20Course/",
                entry_type=EntryType.DIRECTORY,
                modified_date="2024-03-10 14:22",
                size="-",
            ),
            DirectoryEntry(
                name="syllabus.pdf",
                original_href="syllabus.pdf",
                resolved_url="https://example.com/courses/syllabus.pdf",
                entry_type=EntryType.FILE,
                size="1.2M",
            ),
            DirectoryEntry(
                name="Resources/",
                original_href="Resources/",
                resolved_url="https://example.com/courses/Resources/",
                entry_type=EntryType.DIRECTORY,
                modified_date="2024-03-01 10:00",
            ),
            DirectoryEntry(
                name="mystery",
                original_href="mystery",
                resolved_url="https://example.com/courses/mystery",
                entry_type=EntryType.UNKNOWN,
            ),
        ],
    )

    summary = extract_folders(scan_result)

    # 4 visible entries, but only 2 directories extracted
    assert summary.total_visible_entries == 4
    assert summary.total_directories == 2
    assert summary.total_files == 1
    assert summary.total_unknown_entries == 1
    assert len(summary.folders) == 2
    assert summary.duplicates_removed == 0

    course_folder = summary.folders[0]
    assert course_folder.original_name == "Python Complete Course/"
    assert course_folder.original_href == "Python%20Complete%20Course/"
    assert course_folder.source_url == "https://example.com/courses/Python%20Complete%20Course/"
    assert course_folder.preliminary_status == CandidateStatus.POSSIBLE_COURSE
    assert course_folder.modified_date == "2024-03-10 14:22"

    org_folder = summary.folders[1]
    assert org_folder.original_name == "Resources/"
    assert org_folder.original_href == "Resources/"
    assert org_folder.source_url == "https://example.com/courses/Resources/"
    assert org_folder.preliminary_status == CandidateStatus.ORGANIZATIONAL


def test_extract_folders_unicode_and_encoded_names():
    """Verify handling of Unicode, non-English names, and URL-encoded entities."""
    scan_result = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="Apprentissage%20Automatique%20Cours/",
                original_href="Apprentissage%20Automatique%20Cours/",
                resolved_url="https://example.com/courses/Apprentissage%20Automatique%20Cours/",
                entry_type=EntryType.DIRECTORY,
            ),
            DirectoryEntry(
                name="Programación en Python Curso Completo/",
                original_href="Programaci%C3%B3n%20en%20Python/",
                resolved_url="https://example.com/courses/Programaci%C3%B3n%20en%20Python/",
                entry_type=EntryType.DIRECTORY,
            ),
            DirectoryEntry(
                name="机器学习基础教程/",
                original_href="%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/",
                resolved_url="https://example.com/courses/%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/",
                entry_type=EntryType.DIRECTORY,
            ),
        ],
    )

    summary = extract_folders(scan_result)
    assert len(summary.folders) == 3

    assert summary.folders[0].original_name == "Apprentissage%20Automatique%20Cours/"
    assert summary.folders[0].normalized_name == "Apprentissage Automatique Cours"
    assert summary.folders[0].preliminary_status == CandidateStatus.POSSIBLE_COURSE

    assert summary.folders[1].original_name == "Programación en Python Curso Completo/"
    assert summary.folders[1].preliminary_status == CandidateStatus.POSSIBLE_COURSE

    assert summary.folders[2].original_name == "机器学习基础教程/"
    assert summary.folders[2].normalized_name == "机器学习基础教程"


def test_extract_folders_duplicate_url_handling():
    """Verify duplicate identical URLs are removed while retaining the first occurrence."""
    target_url = "https://example.com/courses/python-101/"
    scan_result = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="python-101/",
                original_href="python-101/",
                resolved_url=target_url,
                entry_type=EntryType.DIRECTORY,
            ),
            # Duplicate identical URL with different text representation in HTML
            DirectoryEntry(
                name="Python 101 Link 2/",
                original_href="python-101/",
                resolved_url=target_url,
                entry_type=EntryType.DIRECTORY,
            ),
        ],
    )

    summary = extract_folders(scan_result)
    assert len(summary.folders) == 1
    assert summary.duplicates_removed == 1
    assert summary.removed_duplicate_urls == [target_url]
    # Retains first occurrence
    assert summary.folders[0].original_name == "python-101/"


def test_extract_folders_same_name_different_urls_preserved():
    """Verify that entries with the same folder name but DIFFERENT URLs are NOT merged."""
    scan_result = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="lab/",
                original_href="section-a/lab/",
                resolved_url="https://example.com/courses/section-a/lab/",
                entry_type=EntryType.DIRECTORY,
            ),
            DirectoryEntry(
                name="lab/",
                original_href="section-b/lab/",
                resolved_url="https://example.com/courses/section-b/lab/",
                entry_type=EntryType.DIRECTORY,
            ),
        ],
    )

    summary = extract_folders(scan_result)
    assert len(summary.folders) == 2
    assert summary.duplicates_removed == 0
    assert summary.folders[0].source_url != summary.folders[1].source_url


def test_extract_folders_empty_scanner_results():
    """Verify extraction handles empty scan results without errors."""
    empty_scan = ScanResult(
        url="https://example.com/empty/",
        is_directory_listing=False,
        entries=[],
    )

    summary = extract_folders(empty_scan)
    assert len(summary.folders) == 0
    assert summary.total_visible_entries == 0
    assert summary.duplicates_removed == 0


def test_extract_folders_makes_no_network_requests(monkeypatch: pytest.MonkeyPatch):
    """Verify that the folder extraction pipeline makes absolutely ZERO network calls."""
    import httpx

    def fail_if_network_called(*args, **kwargs):
        raise AssertionError("Network was unexpectedly accessed during folder extraction!")

    monkeypatch.setattr(httpx.Client, "stream", fail_if_network_called)
    monkeypatch.setattr(httpx.Client, "get", fail_if_network_called)

    scan_result = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="python-course/",
                original_href="python-course/",
                resolved_url="https://example.com/courses/python-course/",
                entry_type=EntryType.DIRECTORY,
            ),
            DirectoryEntry(
                name="assets/",
                original_href="assets/",
                resolved_url="https://example.com/courses/assets/",
                entry_type=EntryType.DIRECTORY,
            ),
        ],
    )

    # Should execute purely locally in memory
    summary = extract_folders(scan_result)
    assert len(summary.folders) == 2


def test_cli_output_includes_extraction_summary(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    """Test that running the CLI with --url outputs the Phase 3 extraction metrics and records."""
    html_sample = """<html><head><title>Index of /courses</title></head><body>
<table>
<tr><td><a href="Python%20Complete%20Course/">Python Complete Course/</a></td></tr>
<tr><td><a href="Resources/">Resources/</a></td></tr>
<tr><td><a href="notes/">notes/</a></td></tr>
<tr><td><a href="file.txt">file.txt</a></td></tr>
</table></body></html>"""

    target_url = "https://example.com/courses/"

    def mock_fetch(url, **kwargs):
        return html_sample, target_url

    monkeypatch.setattr("course_atlas.scanner.fetch_page", mock_fetch)

    exit_code = main(["--url", target_url])
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "Possible Course Cands   : 1" in captured.out
    assert "Organizational Folders  : 1" in captured.out
    assert "Unclassified (Unknown)  : 1" in captured.out
    assert "[POSSIBLE_COURSE]" in captured.out
    assert "[ORGANIZATIONAL]" in captured.out
    assert "[UNKNOWN]" in captured.out
    assert "Python Complete Course/" in captured.out
    assert "Resources/" in captured.out
    assert "Clickable URL: https://example.com/courses/Python%20Complete%20Course/" in captured.out
    assert "Scan and folder extraction completed." in captured.out
