"""Catalog builder converting Phase 2-4 outputs into unified, grouped catalog records."""

from collections import Counter

from course_atlas.catalog.models import Catalog, CatalogRecord, CatalogStatistics
from course_atlas.extractor.models import CandidateStatus, ExtractedFolder, ExtractionSummary
from course_atlas.intelligence.classification_models import (
    ClassificationSummary,
    ClassifiedCourseRecord,
)
from course_atlas.scanner.models import EntryType, ScanResult

DEFAULT_LOW_CONFIDENCE_THRESHOLD = 0.7


def _index_extracted_folders(
    extraction_summary: ExtractionSummary | None,
) -> tuple[dict[tuple[str, str], ExtractedFolder], dict[str, ExtractedFolder]]:
    """Build lookups for matching ExtractedFolder metadata onto classified records."""
    by_pair: dict[tuple[str, str], ExtractedFolder] = {}
    by_url: dict[str, ExtractedFolder] = {}
    if not extraction_summary:
        return by_pair, by_url

    for folder in extraction_summary.folders:
        by_pair[(folder.source_url, folder.original_name)] = folder
        if folder.source_url not in by_url:
            by_url[folder.source_url] = folder

    return by_pair, by_url


def _record_from_classified(
    classified: ClassifiedCourseRecord,
    folder: ExtractedFolder | None,
) -> CatalogRecord:
    """Create a CatalogRecord from a Phase 4 classified record and optional Phase 3 folder."""
    return CatalogRecord(
        original_name=classified.original_name,
        course_title=classified.course_title,
        main_category=classified.main_category_name or "Unknown",
        main_category_id=classified.main_category_id,
        subcategory=classified.subcategory or "Unknown",
        tags=list(classified.tags),
        title_language=classified.title_language or "Unknown",
        teaching_language=classified.teaching_language or "Unknown",
        confidence=classified.confidence,
        reasoning=classified.reasoning,
        needs_review=classified.needs_review,
        preliminary_status=classified.preliminary_status,
        original_href=classified.original_href,
        source_url=classified.source_url,
        visible_size=folder.visible_size if folder else None,
        modified_date=folder.modified_date if folder else None,
        error_message=classified.error_message,
    )


def _record_from_extracted(folder: ExtractedFolder) -> CatalogRecord:
    """Create a CatalogRecord from a Phase 3 ExtractedFolder when classification is absent."""
    is_org = folder.preliminary_status == CandidateStatus.ORGANIZATIONAL
    fallback_title = folder.normalized_name or folder.original_name
    return CatalogRecord(
        original_name=folder.original_name,
        course_title=fallback_title,
        main_category="Unknown",
        main_category_id="",
        subcategory="Unknown",
        tags=["Organizational"] if is_org else [],
        title_language="Unknown",
        teaching_language="Unknown",
        confidence=None,
        reasoning=(
            "Identified as an organizational directory in Phase 3."
            if is_org
            else "Folder has not been classified by Gemini."
        ),
        needs_review=not is_org,
        review_reason=None if is_org else "Classification missing (not classified)",
        preliminary_status=folder.preliminary_status.value,
        original_href=folder.original_href,
        source_url=folder.source_url,
        visible_size=folder.visible_size,
        modified_date=folder.modified_date,
    )


def _evaluate_review_status(
    record: CatalogRecord,
    low_confidence_threshold: float,
) -> CatalogRecord:
    """Evaluate review flags and review reasons without altering original names or URLs."""
    is_org = record.preliminary_status == CandidateStatus.ORGANIZATIONAL.value
    reasons: list[str] = []

    if not record.original_name.strip():
        reasons.append("Original folder name is missing")
    if not record.source_url.strip():
        reasons.append("Original source URL is missing")

    if is_org:
        # Organizational folders go to Other Folders unless core identity fields are missing
        if reasons:
            return record.model_copy(
                update={
                    "needs_review": True,
                    "review_reason": record.review_reason or "; ".join(reasons),
                }
            )
        return record.model_copy(update={"needs_review": False, "review_reason": None})

    if record.error_message:
        reasons.append(f"Classification failed: {record.error_message}")

    missing_required: list[str] = []
    if not record.course_title.strip():
        missing_required.append("course_title")
    if not record.main_category.strip() or record.main_category.strip().lower() == "unknown":
        missing_required.append("main_category")
    if not record.subcategory.strip() or record.subcategory.strip().lower() == "unknown":
        missing_required.append("subcategory")

    if missing_required:
        reasons.append(f"Missing or uncertain fields: {', '.join(missing_required)}")

    if record.confidence is None:
        if not record.error_message:
            reasons.append("Classification confidence is unavailable")
    elif record.confidence < low_confidence_threshold:
        reasons.append(f"Low confidence ({record.confidence:.2f} < {low_confidence_threshold:.2f})")

    if record.preliminary_status == CandidateStatus.UNKNOWN.value and (
        record.needs_review
        or record.confidence is None
        or record.confidence < low_confidence_threshold
        or bool(missing_required)
    ):
        reasons.append("Course identification is uncertain (preliminary status: unknown)")

    if record.review_reason:
        reasons.insert(0, record.review_reason)
    elif record.needs_review and not reasons:
        reasons.append(record.reasoning.strip() or "Flagged for human review by classifier")

    needs_review = record.needs_review or bool(reasons)
    deduped_reasons = list(dict.fromkeys(r for r in reasons if r))
    review_reason = "; ".join(deduped_reasons) if needs_review and deduped_reasons else None

    return record.model_copy(
        update={
            "needs_review": needs_review,
            "review_reason": review_reason,
        }
    )


def _compute_statistics(
    source_website: str | None,
    all_records: list[CatalogRecord],
    catalog_records: list[CatalogRecord],
    review_records: list[CatalogRecord],
    organizational_records: list[CatalogRecord],
    classification_summary: ClassificationSummary | None,
    extraction_summary: ExtractionSummary | None,
    scan_result: ScanResult | None,
    has_direct_records: bool,
) -> CatalogStatistics:
    """Compute catalog summary statistics strictly from available inputs."""
    if extraction_summary is not None:
        total_entries_scanned: int | None = extraction_summary.total_visible_entries
        total_folders: int | None = extraction_summary.total_directories
        total_files: int | None = extraction_summary.total_files
    elif scan_result is not None:
        total_entries_scanned = scan_result.total_entries
        total_folders = scan_result.total_directories
        total_files = scan_result.total_files
    else:
        total_entries_scanned = None
        total_files = None
        total_folders = (
            classification_summary.total_folders_received
            if classification_summary is not None
            else len(all_records)
        )

    if classification_summary is not None:
        per_record_failures = sum(1 for r in all_records if r.error_message)
        classification_failures: int | None = max(
            per_record_failures,
            classification_summary.api_failures,
        )
    elif has_direct_records:
        classification_failures = sum(1 for r in all_records if r.error_message)
    else:
        classification_failures = None

    course_candidates = catalog_records + review_records
    counts = Counter((rec.main_category.strip() or "Unknown") for rec in course_candidates)
    sorted_distribution = dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    return CatalogStatistics(
        source_website=source_website,
        total_entries_scanned=total_entries_scanned,
        total_folders=total_folders,
        total_files=total_files,
        total_course_candidates=len(course_candidates),
        successfully_classified_courses=len(catalog_records),
        records_needing_review=len(review_records),
        organizational_folders=len(organizational_records),
        classification_failures=classification_failures,
        category_distribution=sorted_distribution,
    )


def build_catalog(
    classification_summary: ClassificationSummary | None = None,
    extraction_summary: ExtractionSummary | None = None,
    scan_result: ScanResult | None = None,
    source_website: str | None = None,
    records: list[CatalogRecord] | None = None,
    low_confidence_threshold: float = DEFAULT_LOW_CONFIDENCE_THRESHOLD,
) -> Catalog:
    """Build a structured, categorized Catalog from existing Phase 2-4 outputs.

    Does not perform any network requests, folder crawling, or Gemini API calls.
    """
    resolved_source = source_website or (scan_result.url if scan_result else None)
    raw_records: list[CatalogRecord] = []

    if records is not None:
        raw_records = list(records)
    elif classification_summary is not None:
        by_pair, by_url = _index_extracted_folders(extraction_summary)
        matched_keys: set[tuple[str, str]] = set()

        for classified in classification_summary.records:
            matched_folder = by_pair.get(
                (classified.source_url, classified.original_name)
            ) or by_url.get(classified.source_url)
            if matched_folder:
                matched_keys.add((matched_folder.source_url, matched_folder.original_name))
            raw_records.append(_record_from_classified(classified, matched_folder))

        if extraction_summary is not None:
            for folder in extraction_summary.folders:
                if (folder.source_url, folder.original_name) not in matched_keys:
                    raw_records.append(_record_from_extracted(folder))
    elif extraction_summary is not None:
        for folder in extraction_summary.folders:
            raw_records.append(_record_from_extracted(folder))
    elif scan_result is not None:
        for entry in scan_result.entries:
            if entry.entry_type == EntryType.DIRECTORY:
                raw_records.append(
                    _record_from_extracted(
                        ExtractedFolder(
                            original_name=entry.name,
                            original_href=entry.original_href,
                            source_url=entry.resolved_url,
                            preliminary_status=CandidateStatus.UNKNOWN,
                            visible_size=entry.size,
                            modified_date=entry.modified_date,
                        )
                    )
                )

    evaluated_records: list[CatalogRecord] = []
    catalog_records: list[CatalogRecord] = []
    review_records: list[CatalogRecord] = []
    organizational_records: list[CatalogRecord] = []

    for rec in raw_records:
        evaluated = _evaluate_review_status(rec, low_confidence_threshold)
        evaluated_records.append(evaluated)

        if (
            evaluated.preliminary_status == CandidateStatus.ORGANIZATIONAL.value
            and not evaluated.needs_review
        ):
            organizational_records.append(evaluated)
        elif evaluated.needs_review:
            review_records.append(evaluated)
        else:
            catalog_records.append(evaluated)

    statistics = _compute_statistics(
        source_website=resolved_source,
        all_records=evaluated_records,
        catalog_records=catalog_records,
        review_records=review_records,
        organizational_records=organizational_records,
        classification_summary=classification_summary,
        extraction_summary=extraction_summary,
        scan_result=scan_result,
        has_direct_records=records is not None,
    )

    return Catalog(
        source_website=resolved_source,
        records=evaluated_records,
        catalog_records=catalog_records,
        review_records=review_records,
        organizational_records=organizational_records,
        statistics=statistics,
    )
