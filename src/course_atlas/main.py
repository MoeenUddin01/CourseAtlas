"""CourseAtlas main CLI entry point."""

import argparse
import sys

from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger, setup_logging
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
    """Scan the user-provided URL and display terminal summary."""
    print(f"\nScanning: {url}")
    print("=" * 60)

    try:
        result = scan_directory(
            url=url,
            timeout_seconds=settings.http_timeout_seconds,
            max_response_bytes=settings.max_response_bytes,
            user_agent=settings.user_agent,
        )
    except (InvalidURLError, FetchError) as err:
        print(f"Error scanning URL: {err}", file=sys.stderr)
        return 1

    print(f"Requested URL    : {result.url}")
    print(f"Directory Listing: {'Yes' if result.is_directory_listing else 'No'}")
    print(f"Total Entries    : {result.total_entries}")
    print(f"  - Folders      : {result.total_directories}")
    print(f"  - Files        : {result.total_files}")
    print(f"  - Unknown      : {result.total_unknown}")

    if result.message:
        print(f"Notice           : {result.message}")

    if result.entries:
        print("\nDiscovered Entries:")
        print("-" * 60)
        for i, entry in enumerate(result.entries, start=1):
            meta_parts = []
            if entry.size:
                meta_parts.append(f"size={entry.size}")
            if entry.modified_date:
                meta_parts.append(f"modified={entry.modified_date}")
            meta_str = f" ({', '.join(meta_parts)})" if meta_parts else ""

            print(f"{i:3d}. [{entry.entry_type.value.upper():<9}] {entry.name}{meta_str}")
            print(f"     Original Href: {entry.original_href}")
            print(f"     Resolved URL : {entry.resolved_url}")

    print("=" * 60)
    print("Scan completed successfully. No folders were entered or followed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Main application entry point.

    Initializes settings and logging. If a --url argument is provided,
    runs the Phase 2 directory scanner. Otherwise displays Phase 1 startup confirmation.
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

    print("Startup completed successfully. Phase 1 & 2 foundations are operational.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
