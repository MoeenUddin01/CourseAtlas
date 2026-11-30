"""Folder extraction and normalization pipeline.

Takes ScanResult from Phase 2 scanner, filters for directory entries,
preserves original names and URLs, performs conservative duplicate detection,
and assigns preliminary candidate statuses.

CRITICAL: Never performs any network requests or crawls into discovered folders.
"""

from course_atlas.core.logging import get_logger
from course_atlas.extractor.heuristics import determine_candidate_status, normalize_folder_name
from course_atlas.extractor.models import ExtractedFolder, ExtractionSummary
from course_atlas.scanner.models import EntryType, ScanResult

logger = get_logger(__name__)


def extract_folders(scan_result: ScanResult) -> ExtractionSummary:
    """Extract, normalize, and classify folder entries from a scan result.

    Requirements:
    - Only processes entries with entry_type == DIRECTORY.
    - Preserves exact original displayed folder name.
    - Preserves exact original href.
    - Preserves exact resolved source URL.
    - Preserves available metadata (size, modified_date).
    - Conservative duplicate handling: checks resolved URL uniqueness.
      If two entries share the same URL, only the first is retained,
      recording the duplicate URL.
      Two folders with the SAME name but DIFFERENT URLs are NOT considered duplicates.

    Args:
        scan_result: ScanResult object returned by Phase 2 scanner.

    Returns:
        ExtractionSummary: Structured collection of folder records and metrics.
    """
    seen_urls: set[str] = set()
    extracted_folders: list[ExtractedFolder] = []
    removed_duplicates: list[str] = []

    for entry in scan_result.entries:
        # Strictly select only entries recognized as directories
        if entry.entry_type != EntryType.DIRECTORY:
            continue

        resolved_url = entry.resolved_url

        # Check for duplicate identical URLs
        if resolved_url in seen_urls:
            logger.info("Removing duplicate directory entry for URL: %s", resolved_url)
            removed_duplicates.append(resolved_url)
            continue

        seen_urls.add(resolved_url)

        # Generate normalized comparison name while preserving exact original_name
        norm_name = normalize_folder_name(entry.name)
        status = determine_candidate_status(entry.name)

        folder = ExtractedFolder(
            original_name=entry.name,
            original_href=entry.original_href,
            source_url=resolved_url,
            entry_type="directory",
            preliminary_status=status,
            visible_size=entry.size,
            modified_date=entry.modified_date,
            normalized_name=norm_name,
        )
        extracted_folders.append(folder)

    summary = ExtractionSummary(
        folders=extracted_folders,
        total_visible_entries=scan_result.total_entries,
        total_directories=scan_result.total_directories,
        total_files=scan_result.total_files,
        total_unknown_entries=scan_result.total_unknown,
        duplicates_removed=len(removed_duplicates),
        removed_duplicate_urls=removed_duplicates,
    )

    logger.info(
        "Extraction completed: %d unique folders extracted, %d duplicates removed",
        len(extracted_folders),
        len(removed_duplicates),
    )

    return summary
