"""CourseAtlas main CLI entry point."""

import argparse
import sys

from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger, setup_logging
from course_atlas.extractor import extract_folders
from course_atlas.scanner import FetchError, InvalidURLError, scan_directory


def parse_arguments(args: list[str] | None = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        prog="course-atlas",
        description="CourseAtlas - Discover and categorize course directory listings.",
    )
    parser.add_argument(
        "--url",
        type=str,
        help="Target website URL to scan (inspects only this single page; never enters folders).",
    )
    return parser.parse_args(args)


def run_scanner(url: str, settings: Settings) -> int:
    """Scan the user-provided URL, extract folder records, and display summary."""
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

    # Run Phase 3 extraction pipeline on the scan result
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

    print("=" * 60)
    print("Scan and folder extraction completed. No folders were entered or followed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Main application entry point.

    Initializes settings and logging. If a --url argument is provided,
    runs directory scanner and folder extraction. Otherwise displays startup confirmation.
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
        return run_scanner(args.url, settings)

    print("Startup completed successfully. Phase 1, 2 & 3 foundations are operational.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
