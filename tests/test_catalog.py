"""Tests for Phase 5 unified catalog construction and record categorization."""

from course_atlas.catalog import build_catalog
from course_atlas.catalog.models import CatalogRecord
from course_atlas.extractor.models import CandidateStatus, ExtractedFolder, ExtractionSummary
from course_atlas.intelligence.classification_models import (
    ClassificationSummary,
    ClassifiedCourseRecord,
)
from course_atlas.scanner.models import DirectoryEntry, EntryType, ScanResult


def _make_sample_scan_result() -> ScanResult:
    return ScanResult(
        url="https://example.com/courses/",
        is_directory_listing=True,
        entries=[
            DirectoryEntry(
                name="Python_Complete_Course/",
                original_href="Python_Complete_Course/",
                resolved_url="https://example.com/courses/Python_Complete_Course/",
                entry_type=EntryType.DIRECTORY,
                size="-",
                modified_date="2025-11-01 10:00",
            ),
            DirectoryEntry(
                name="دورة البرمجة/",
                original_href="%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/",
                resolved_url=(
                    "https://example.com/courses/"
                    "%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/"
                ),
                entry_type=EntryType.DIRECTORY,
                size="2.4G",
                modified_date="2025-11-02 12:00",
            ),
            DirectoryEntry(
                name="Resources/",
                original_href="Resources/",
                resolved_url="https://example.com/courses/Resources/",
                entry_type=EntryType.DIRECTORY,
                size="-",
                modified_date="2025-10-15 09:00",
            ),
            DirectoryEntry(
                name="README.txt",
                original_href="README.txt",
                resolved_url="https://example.com/courses/README.txt",
                entry_type=EntryType.FILE,
                size="1.2K",
                modified_date="2025-10-10 08:00",
            ),
        ],
    )


def _make_sample_extraction() -> ExtractionSummary:
    return ExtractionSummary(
        folders=[
            ExtractedFolder(
                original_name="Python_Complete_Course/",
                original_href="Python_Complete_Course/",
                source_url="https://example.com/courses/Python_Complete_Course/",
                preliminary_status=CandidateStatus.POSSIBLE_COURSE,
                visible_size="-",
                modified_date="2025-11-01 10:00",
                normalized_name="Python_Complete_Course",
            ),
            ExtractedFolder(
                original_name="دورة البرمجة/",
                original_href="%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/",
                source_url=(
                    "https://example.com/courses/"
                    "%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/"
                ),
                preliminary_status=CandidateStatus.UNKNOWN,
                visible_size="2.4G",
                modified_date="2025-11-02 12:00",
                normalized_name="دورة البرمجة",
            ),
            ExtractedFolder(
                original_name="Resources/",
                original_href="Resources/",
                source_url="https://example.com/courses/Resources/",
                preliminary_status=CandidateStatus.ORGANIZATIONAL,
                visible_size="-",
                modified_date="2025-10-15 09:00",
                normalized_name="Resources",
            ),
        ],
        total_visible_entries=4,
        total_directories=3,
        total_files=1,
        total_unknown_entries=0,
    )


def test_catalog_construction_preserves_names_urls_and_separates_groups():
    """Catalog builder unifies metadata, preserves exact URLs/names, and separates sheets."""
    scan_result = _make_sample_scan_result()
    extraction = _make_sample_extraction()
    classification = ClassificationSummary(
        records=[
            ClassifiedCourseRecord(
                original_name="Python_Complete_Course/",
                original_href="Python_Complete_Course/",
                source_url="https://example.com/courses/Python_Complete_Course/",
                preliminary_status="possible_course",
                course_title="Complete Python Course",
                main_category_id="01",
                main_category_name="Programming & Software Development",
                subcategory="Python Development",
                tags=["Python", "Beginner"],
                title_language="English",
                teaching_language="Unknown",
                confidence=0.96,
                reasoning="Clear Python programming course.",
                needs_review=False,
            ),
            ClassifiedCourseRecord(
                original_name="دورة البرمجة/",
                original_href="%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/",
                source_url=(
                    "https://example.com/courses/"
                    "%D8%AF%D9%88%D8%B1%D8%A9%20%D8%A7%D9%84%D8%A8%D8%B1%D9%85%D8%AC%D8%A9/"
                ),
                preliminary_status="unknown",
                course_title="Programming Course (Arabic)",
                main_category_id="01",
                main_category_name="Programming & Software Development",
                subcategory="Software Architecture & Design Patterns",
                tags=["Arabic"],
                title_language="Arabic",
                teaching_language="Arabic",
                confidence=0.55,
                reasoning="Broad programming topic without framework details.",
                needs_review=False,
            ),
            ClassifiedCourseRecord(
                original_name="Resources/",
                original_href="Resources/",
                source_url="https://example.com/courses/Resources/",
                preliminary_status="organizational",
                course_title="Resources",
                main_category_id="10",
                main_category_name="Other Technology Topics",
                subcategory="Developer Productivity & CLI Tools",
                tags=["Organizational"],
                title_language="English",
                teaching_language="Unknown",
                confidence=1.0,
                reasoning="Skipped organizational directory.",
                needs_review=False,
            ),
        ],
        total_folders_received=3,
        classified_course_candidates=2,
        organizational_folders_skipped=1,
    )

    catalog = build_catalog(
        classification_summary=classification,
        extraction_summary=extraction,
        scan_result=scan_result,
    )

    assert catalog.source_website == "https://example.com/courses/"
    assert len(catalog.records) == 3
    assert len(catalog.catalog_records) == 1
    assert len(catalog.review_records) == 1
    assert len(catalog.organizational_records) == 1

    # Original name and URL strictly preserved with metadata merged from extraction
    py_rec = catalog.catalog_records[0]
    assert py_rec.original_name == "Python_Complete_Course/"
    assert py_rec.source_url == "https://example.com/courses/Python_Complete_Course/"
    assert py_rec.visible_size == "-"
    assert py_rec.modified_date == "2025-11-01 10:00"

    # Low confidence record routed to Needs Review with explicit reason
    ar_rec = catalog.review_records[0]
    assert ar_rec.original_name == "دورة البرمجة/"
    assert ar_rec.needs_review is True
    assert ar_rec.review_reason is not None
    assert "Low confidence" in ar_rec.review_reason
    assert ar_rec.visible_size == "2.4G"

    # Organizational record separated
    org_rec = catalog.organizational_records[0]
    assert org_rec.original_name == "Resources/"
    assert org_rec.preliminary_status == "organizational"

    # Statistics reflect exact scan/extraction/classification figures
    assert catalog.statistics.total_entries_scanned == 4
    assert catalog.statistics.total_folders == 3
    assert catalog.statistics.total_files == 1
    assert catalog.statistics.total_course_candidates == 2
    assert catalog.statistics.successfully_classified_courses == 1
    assert catalog.statistics.records_needing_review == 1
    assert catalog.statistics.organizational_folders == 1
    assert catalog.statistics.classification_failures == 0
    assert catalog.statistics.category_distribution == {
        "Programming & Software Development": 2,
    }


def test_missing_classification_and_failed_records_handled_gracefully():
    """Missing classifications and API failures remain intact and route to Needs Review."""
    extraction = _make_sample_extraction()

    # Build catalog strictly from Phase 3 extraction (no Phase 4 classification run)
    catalog_without_llm = build_catalog(extraction_summary=extraction)
    assert len(catalog_without_llm.catalog_records) == 0
    assert len(catalog_without_llm.review_records) == 2
    assert len(catalog_without_llm.organizational_records) == 1
    assert catalog_without_llm.statistics.classification_failures is None
    assert catalog_without_llm.statistics.source_website is None

    # Failed API classification + missing fields directly via CatalogRecord
    failed = CatalogRecord(
        original_name="Broken_Folder/",
        course_title="Broken_Folder",
        main_category="Unknown",
        subcategory="Unknown",
        confidence=0.0,
        needs_review=True,
        preliminary_status="possible_course",
        original_href="Broken_Folder/",
        source_url="https://example.com/courses/Broken_Folder/",
        error_message="Gemini timeout",
    )
    missing_fields = CatalogRecord(
        original_name="Mystery/",
        course_title="",
        main_category="Unknown",
        subcategory="",
        confidence=0.9,
        needs_review=False,
        preliminary_status="unknown",
        original_href="Mystery/",
        source_url="https://example.com/courses/Mystery/",
    )

    catalog = build_catalog(records=[failed, missing_fields])
    assert len(catalog.catalog_records) == 0
    assert len(catalog.review_records) == 2
    assert catalog.review_records[0].original_name == "Broken_Folder/"
    assert catalog.review_records[0].source_url == "https://example.com/courses/Broken_Folder/"
    assert "Classification failed: Gemini timeout" in (
        catalog.review_records[0].review_reason or ""
    )
    assert "Missing or uncertain fields" in (catalog.review_records[1].review_reason or "")
    assert catalog.statistics.total_entries_scanned is None
    assert catalog.statistics.total_files is None
    assert catalog.statistics.classification_failures == 1
