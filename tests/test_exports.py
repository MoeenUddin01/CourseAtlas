"""Tests for Phase 5 Excel, CSV, JSON exporters, output management, and CLI integration."""

import csv
import json
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from course_atlas.catalog import build_catalog
from course_atlas.catalog.models import Catalog, CatalogRecord
from course_atlas.config.settings import Settings
from course_atlas.exports import CSV_HEADERS, export_catalog
from course_atlas.main import main
from course_atlas.scanner.models import DirectoryEntry, EntryType, ScanResult


def _build_rich_test_catalog() -> Catalog:
    records = [
        CatalogRecord(
            original_name="Python_Bootcamp_2025/",
            course_title="Python Bootcamp 2025",
            main_category="Programming & Software Development",
            main_category_id="01",
            subcategory="Python Development",
            tags=["Python", "Backend"],
            title_language="English",
            teaching_language="English",
            confidence=0.95,
            reasoning="Explicit Python bootcamp course.",
            needs_review=False,
            preliminary_status="possible_course",
            original_href="Python_Bootcamp_2025/",
            source_url="https://example.com/files/Python_Bootcamp_2025/",
            visible_size="1.5G",
            modified_date="2025-11-10 09:30",
        ),
        CatalogRecord(
            original_name="تعلم بايثون من الصفر/",
            course_title="تعلم بايثون من الصفر",
            main_category="Programming & Software Development",
            main_category_id="01",
            subcategory="Python Development",
            tags=["Python", "Arabic"],
            title_language="Arabic",
            teaching_language="Arabic",
            confidence=0.92,
            reasoning="Arabic Python course folder.",
            needs_review=False,
            preliminary_status="possible_course",
            original_href="arabic-python/",
            source_url="https://example.com/files/%D8%AA%D8%B9%D9%84%D9%85/",
            visible_size="800M",
            modified_date="2025-11-11 14:00",
        ),
        CatalogRecord(
            original_name="اردو مشین لرننگ کورس/",
            course_title="اردو مشین لرننگ کورس",
            main_category="Artificial Intelligence & Machine Learning",
            main_category_id="02",
            subcategory="Machine Learning Fundamentals",
            tags=["ML", "Urdu"],
            title_language="Urdu",
            teaching_language="Urdu",
            confidence=0.50,
            reasoning="Low confidence heuristic classification.",
            needs_review=True,
            preliminary_status="unknown",
            original_href="urdu-ml/",
            source_url="https://example.com/files/urdu-ml/",
            visible_size="450M",
            modified_date="2025-11-12 16:45",
        ),
        CatalogRecord(
            original_name="assets/",
            course_title="assets",
            main_category="Other Technology Topics",
            main_category_id="10",
            subcategory="Developer Productivity & CLI Tools",
            tags=["Organizational"],
            title_language="English",
            teaching_language="Unknown",
            confidence=1.0,
            reasoning="Organizational folder skipped.",
            needs_review=False,
            preliminary_status="organizational",
            original_href="assets/",
            source_url="https://example.com/files/assets/",
            visible_size="-",
            modified_date="2025-10-01 00:00",
        ),
    ]
    return build_catalog(
        records=records,
        source_website="https://example.com/files/",
    )


def test_excel_export_worksheets_hyperlinks_filters_and_freeze(tmp_path: Path):
    """Verify Excel workbook structure, hyperlinks, filters, frozen panes, and stats."""
    catalog = _build_rich_test_catalog()
    result = export_catalog(catalog, output_dir=tmp_path)

    assert result.excel_path.exists()
    wb = load_workbook(result.excel_path)

    assert wb.sheetnames == ["Catalog", "Needs Review", "Other Folders", "Summary"]

    # Sheet 1: Catalog
    catalog_ws = wb["Catalog"]
    assert catalog_ws.freeze_panes == "A2"
    assert catalog_ws.auto_filter.ref == "A1:L3"
    assert catalog_ws.max_row == 3  # 1 header + 2 successful course records
    assert catalog_ws.cell(row=2, column=1).value == "Python Bootcamp 2025"
    assert catalog_ws.cell(row=2, column=2).value == "Python_Bootcamp_2025/"
    url_cell = catalog_ws.cell(row=2, column=10)
    assert url_cell.value == "https://example.com/files/Python_Bootcamp_2025/"
    assert url_cell.hyperlink is not None
    assert url_cell.hyperlink.target == "https://example.com/files/Python_Bootcamp_2025/"
    assert catalog_ws.cell(row=3, column=2).value == "تعلم بايثون من الصفر/"

    # Sheet 2: Needs Review
    review_ws = wb["Needs Review"]
    assert review_ws.freeze_panes == "A2"
    assert review_ws.auto_filter.ref == "A1:K2"
    assert review_ws.max_row == 2
    assert review_ws.cell(row=2, column=1).value == "اردو مشین لرننگ کورس/"
    review_url_cell = review_ws.cell(row=2, column=9)
    assert review_url_cell.hyperlink is not None
    assert review_url_cell.hyperlink.target == "https://example.com/files/urdu-ml/"

    # Sheet 3: Other Folders
    other_ws = wb["Other Folders"]
    assert other_ws.freeze_panes == "A2"
    assert other_ws.auto_filter.ref == "A1:F2"
    assert other_ws.max_row == 2
    assert other_ws.cell(row=2, column=1).value == "assets/"
    other_url_cell = other_ws.cell(row=2, column=4)
    assert other_url_cell.hyperlink is not None
    assert other_url_cell.hyperlink.target == "https://example.com/files/assets/"

    # Sheet 4: Summary (unavailable scan stats are explicitly marked 'Unavailable')
    summary_ws = wb["Summary"]
    summary_map = {
        summary_ws.cell(row=r, column=1).value: summary_ws.cell(row=r, column=2).value
        for r in range(2, summary_ws.max_row + 1)
    }
    assert summary_map["Source Website"] == "https://example.com/files/"
    assert summary_map["Total Entries Scanned"] == "Unavailable"
    assert summary_map["Total Files"] == "Unavailable"
    assert summary_map["Total Course Candidates"] == 3
    assert summary_map["Successfully Classified Courses"] == 2
    assert summary_map["Records Needing Review"] == 1
    assert summary_map["Organizational Folders"] == 1


def test_csv_export_columns_and_unicode_preservation(tmp_path: Path):
    """Verify CSV column order, plain URLs, and Arabic/Urdu Unicode preservation."""
    catalog = _build_rich_test_catalog()
    result = export_catalog(catalog, output_dir=tmp_path)

    assert result.csv_path.exists()
    with result.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))

    assert rows[0] == CSV_HEADERS
    assert len(rows) == 5  # header + 4 records

    # Ensure Arabic and Urdu strings and plain URLs are preserved without Excel formulas
    first_row = dict(zip(rows[0], rows[1], strict=True))
    assert first_row["tags"] == "Python, Backend"
    assert first_row["source_url"] == "https://example.com/files/Python_Bootcamp_2025/"
    assert not first_row["source_url"].startswith("=HYPERLINK")

    arabic_row = dict(zip(rows[0], rows[2], strict=True))
    assert arabic_row["original_name"] == "تعلم بايثون من الصفر/"

    urdu_row = dict(zip(rows[0], rows[3], strict=True))
    assert urdu_row["original_name"] == "اردو مشین لرننگ کورس/"
    assert urdu_row["needs_review"] == "true"


def test_json_export_validity_unicode_and_metadata(tmp_path: Path):
    """Verify JSON output validity, UTF-8 Unicode preservation, and metadata fields."""
    catalog = _build_rich_test_catalog()
    result = export_catalog(catalog, output_dir=tmp_path)

    raw_text = result.json_path.read_text(encoding="utf-8")
    # Ensure Unicode was written literally (ensure_ascii=False), not \uXXXX escaped
    assert "تعلم بايثون من الصفر" in raw_text
    assert "اردو مشین لرننگ کورس" in raw_text

    data = json.loads(raw_text)
    assert data["metadata"]["application"] == "CourseAtlas"
    assert data["metadata"]["source_website"] == "https://example.com/files/"
    assert data["metadata"]["total_records"] == 4
    # Valid ISO-8601 timestamp check
    datetime.fromisoformat(data["metadata"]["exported_at"])

    assert len(data["courses"]) == 4
    assert data["courses"][0]["tags"] == ["Python", "Backend"]
    assert data["courses"][0]["source_url"] == "https://example.com/files/Python_Bootcamp_2025/"


def test_empty_catalog_export(tmp_path: Path):
    """Exporting an empty catalog succeeds cleanly across all three formats."""
    empty_catalog = build_catalog(source_website="https://example.com/empty/")
    result = export_catalog(empty_catalog, output_dir=tmp_path)

    assert result.total_records == 0
    assert result.excel_path.exists()
    assert result.csv_path.exists()
    assert result.json_path.exists()

    wb = load_workbook(result.excel_path)
    assert wb["Catalog"].max_row == 1
    assert wb["Needs Review"].max_row == 1
    assert wb["Other Folders"].max_row == 1

    json_data = json.loads(result.json_path.read_text(encoding="utf-8"))
    assert json_data["metadata"]["total_records"] == 0
    assert json_data["courses"] == []


def test_timestamped_output_dir_and_no_overwrite(tmp_path: Path):
    """Multiple exports create distinct timestamped directories without overwriting prior files."""
    catalog = _build_rich_test_catalog()
    base_dir = tmp_path / "exports_root"

    first = export_catalog(catalog, output_dir=base_dir)
    sentinel = first.output_directory / "keep_me.txt"
    sentinel.write_text("existing-run-data", encoding="utf-8")

    second = export_catalog(catalog, output_dir=base_dir)

    assert first.output_directory != second.output_directory
    assert first.output_directory.parent == base_dir
    assert second.output_directory.parent == base_dir
    assert sentinel.read_text(encoding="utf-8") == "existing-run-data"
    assert second.excel_path.exists()


def test_refuses_export_inside_src_directory():
    """Export manager refuses to write generated files inside the src/ directory."""
    catalog = build_catalog()
    src_target = Path(__file__).resolve().parents[1] / "src" / "course_atlas"
    with pytest.raises(ValueError, match="inside source directory"):
        export_catalog(catalog, output_dir=src_target)


def test_export_makes_no_http_or_gemini_calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Export workflow strictly operates offline with zero HTTP or Gemini SDK calls."""
    import httpx
    from google import genai

    def _forbid(*args, **kwargs):
        raise AssertionError("Network or Gemini API call attempted during export!")

    monkeypatch.setattr(httpx, "get", _forbid)
    monkeypatch.setattr(httpx, "Client", _forbid)
    monkeypatch.setattr(genai, "Client", _forbid)

    catalog = _build_rich_test_catalog()
    result = export_catalog(catalog, output_dir=tmp_path)

    assert result.excel_path.exists()
    assert result.csv_path.exists()
    assert result.json_path.exists()


def test_cli_export_integration_without_gemini(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Verify CLI --url --export exports files from scanner/extractor without calling Gemini."""
    sample_scan = ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="Docker_Course/",
                original_href="Docker_Course/",
                resolved_url="https://example.com/courses/Docker_Course/",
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

    monkeypatch.setattr("course_atlas.main.scan_directory", lambda **kwargs: sample_scan)
    monkeypatch.setattr("course_atlas.main.get_settings", lambda: Settings(_env_file=None))

    exit_code = main(
        [
            "--url",
            "https://example.com/courses/",
            "--export",
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "Catalog Export Summary:" in captured.out
    assert "course_catalog.xlsx" in captured.out
    assert "course_catalog.csv" in captured.out
    assert "course_catalog.json" in captured.out

    # Ensure exactly one timestamped directory was created with all three files
    subdirs = [p for p in tmp_path.iterdir() if p.is_dir()]
    assert len(subdirs) == 1
    assert (subdirs[0] / "course_catalog.xlsx").exists()
    assert (subdirs[0] / "course_catalog.csv").exists()
    assert (subdirs[0] / "course_catalog.json").exists()
