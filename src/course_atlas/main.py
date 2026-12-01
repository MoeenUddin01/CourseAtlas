"""CourseAtlas main CLI entry point."""

import argparse
import sys
from pathlib import Path

from course_atlas.catalog import build_catalog
from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger, setup_logging
from course_atlas.exports import export_catalog
from course_atlas.extractor import extract_folders
from course_atlas.intelligence import (
    ClassificationSummary,
    GeminiAPIError,
    GeminiConfigurationError,
    classify_folders,
)
from course_atlas.scanner import FetchError, InvalidURLError, scan_directory


def parse_arguments(args: list[str] | None = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        prog="course-atlas",
        description="CourseAtlas - Discover, categorize, and export course directory listings.",
    )
    parser.add_argument(
        "--url",
        type=str,
        help="Target website URL to scan (inspects only this single page; never enters folders).",
    )
    parser.add_argument(
        "--classify",
        action="store_true",
        help="Classify course candidate folders using Google Gemini API.",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export catalog results to Excel (.xlsx), CSV (.csv), and JSON (.json).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Base directory for exported catalog folders (default from configuration).",
    )
    return parser.parse_args(args)


def _print_export_summary(
    output_dir: Path,
    excel_path: Path,
    csv_path: Path,
    json_path: Path,
    catalog_count: int,
    review_count: int,
    org_count: int,
) -> None:
    """Display generated export file paths and record counts."""
    print("\nCatalog Export Summary:")
    print("-" * 60)
    print(f"  - Catalog Courses         : {catalog_count}")
    print(f"  - Needs Review            : {review_count}")
    print(f"  - Organizational Folders  : {org_count}")
    print(f"  - Output Directory        : {output_dir}")
    print(f"  - Excel (.xlsx)           : {excel_path}")
    print(f"  - CSV (.csv)              : {csv_path}")
    print(f"  - JSON (.json)            : {json_path}")


def run_pipeline(
    url: str,
    classify: bool,
    settings: Settings,
    export: bool = False,
    output_dir: Path | None = None,
) -> int:
    """Scan the user URL, extract folders, optionally classify with Gemini, and export."""
    print(f"\nScanning: {url}")
    print("=" * 60)

    try:
        scan_result = scan_directory(
            url=url,
            timeout_seconds=settings.http_timeout_seconds,
            max_response_bytes=settings.max_response_bytes,
            user_agent=settings.user_agent,
        )
    except (InvalidURLError, FetchError) as err:
        print(f"Error scanning URL: {err}", file=sys.stderr)
        return 1

    # Phase 3 extraction pipeline
    extraction = extract_folders(scan_result)

    print(f"Requested URL               : {scan_result.url}")
    print(f"Directory Listing           : {'Yes' if scan_result.is_directory_listing else 'No'}")
    print(f"Total Visible Entries       : {extraction.total_visible_entries}")
    print(f"  - Total Directories       : {extraction.total_directories}")
    print(f"  - Total Files             : {extraction.total_files}")
    print(f"  - Total Unknown           : {extraction.total_unknown_entries}")
    print(f"  - Possible Course Cands   : {extraction.total_possible_courses}")
    print(f"  - Organizational Folders  : {extraction.total_organizational}")
    print(f"  - Unclassified (Unknown)  : {extraction.total_status_unknown}")
    print(f"  - Duplicate URLs Removed  : {extraction.duplicates_removed}")

    if scan_result.message:
        print(f"Notice                      : {scan_result.message}")

    classification_summary: ClassificationSummary | None = None

    if not classify:
        if extraction.folders:
            print("\nExtracted Folder Records:")
            print("-" * 60)
            for i, folder in enumerate(extraction.folders, start=1):
                status_label = f"[{folder.preliminary_status.value.upper()}]"
                print(f"{i:3d}. {status_label:<19} {folder.original_name}")
                print(f"     Original Href: {folder.original_href}")
                print(f"     Clickable URL: {folder.source_url}")
                if folder.modified_date:
                    print(f"     Modified     : {folder.modified_date}")
                if folder.visible_size:
                    print(f"     Size         : {folder.visible_size}")
    else:
        # Phase 4 Gemini classification
        print("\nRunning Gemini Course Classification...")
        print("-" * 60)

        try:
            classification_summary = classify_folders(
                extraction_summary=extraction,
                settings=settings,
            )
        except (GeminiConfigurationError, GeminiAPIError) as err:
            print(f"Classification error: {err}", file=sys.stderr)
            return 1

        print("\nClassification Summary:")
        print(f"  - Total Folders Received  : {classification_summary.total_folders_received}")
        print(
            f"  - Course Candidates       : {classification_summary.classified_course_candidates}"
        )
        print(
            f"  - Organizational Skipped  : {classification_summary.organizational_folders_skipped}"
        )
        print(f"  - Fallback / Unknown      : {classification_summary.unknown_classifications}")
        print(f"  - Needs Review            : {classification_summary.records_requiring_review}")
        print(f"  - API Failures            : {classification_summary.api_failures}")

        print("\nClassified Course Catalog:")
        print("-" * 60)
        for i, rec in enumerate(classification_summary.records, start=1):
            review_tag = " [NEEDS REVIEW]" if rec.needs_review else ""
            print(f"{i:3d}. {rec.course_title}{review_tag}")
            print(f"     Original Name    : {rec.original_name}")
            print(f"     Category         : [{rec.main_category_id}] {rec.main_category_name}")
            print(f"     Subcategory      : {rec.subcategory}")
            if rec.tags:
                print(f"     Tags             : {', '.join(rec.tags)}")
            print(f"     Title Language   : {rec.title_language}")
            print(f"     Teaching Language: {rec.teaching_language}")
            print(f"     Confidence       : {rec.confidence:.2f}")
            print(f"     Reasoning        : {rec.reasoning}")
            print(f"     Clickable URL    : {rec.source_url}")
            print()

    if export:
        # Phase 5 catalog generation and export (no crawling, no Gemini calls)
        catalog = build_catalog(
            classification_summary=classification_summary,
            extraction_summary=extraction,
            scan_result=scan_result,
            low_confidence_threshold=settings.review_confidence_threshold,
        )
        try:
            export_result = export_catalog(
                catalog=catalog,
                output_dir=output_dir,
                settings=settings,
            )
        except ValueError as err:
            print(f"Export error: {err}", file=sys.stderr)
            return 1

        _print_export_summary(
            output_dir=export_result.output_directory,
            excel_path=export_result.excel_path,
            csv_path=export_result.csv_path,
            json_path=export_result.json_path,
            catalog_count=len(catalog.catalog_records),
            review_count=len(catalog.review_records),
            org_count=len(catalog.organizational_records),
        )

    print("=" * 60)
    if classify:
        print("Classification completed successfully. Original URLs and names strictly preserved.")
        print("No folders were entered, and URLs were never sent to Gemini.")
    else:
        print("Scan and folder extraction completed. No folders were entered or followed.")
        print("Tip: Run with --classify to classify course folders with Google Gemini.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Main application entry point.

    Initializes settings and logging.
    If --url is provided, executes directory scanner, extraction, optional classification,
    and optional catalog export. Otherwise displays startup confirmation.
    """
    args = parse_arguments(argv)
    settings: Settings = get_settings()
    setup_logging(settings.log_level)
    logger = get_logger("course_atlas")

    logger.info("Initializing %s v%s...", settings.app_name, settings.app_version)
    logger.info("Environment: %s", settings.environment)
    logger.info("Categories config path: %s", settings.categories_path)

    # Startup confirmation
    print(f"=== {settings.app_name} (v{settings.app_version}) ===")
    print(f"Environment: {settings.environment}")

    if args.url:
        return run_pipeline(
            url=args.url,
            classify=args.classify,
            settings=settings,
            export=args.export,
            output_dir=args.output_dir,
        )

    if args.export:
        print("Error: --export requires --url to specify a directory URL.", file=sys.stderr)
        return 1

    print("Startup completed successfully. Phase 1-5 workflows are operational.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
