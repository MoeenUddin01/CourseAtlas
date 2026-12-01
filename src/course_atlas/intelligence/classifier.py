"""Classification workflow and validation module.

Coordinates folder classification:
- Skips known organizational folders to save tokens/cost.
- Enforces duplicate prevention within a single run.
- Sends candidate folder names to Gemini.
- Strictly validates returned category IDs and subcategories against the loaded taxonomy.
- Preserves original names and URLs from Phase 3 without modification.
- Never sends URLs to Gemini.
"""

from typing import Any

from course_atlas.config.settings import Settings, get_settings
from course_atlas.config.taxonomy_loader import Taxonomy, load_taxonomy
from course_atlas.core.logging import get_logger
from course_atlas.extractor.models import CandidateStatus, ExtractedFolder, ExtractionSummary
from course_atlas.intelligence.classification_models import (
    ClassificationSummary,
    ClassifiedCourseRecord,
    GeminiFolderClassification,
)
from course_atlas.intelligence.gemini_client import (
    GeminiAPIError,
    GeminiConfigurationError,
    classify_folders_with_gemini,
)
from course_atlas.intelligence.prompts import (
    build_classification_system_prompt,
    build_user_classification_prompt,
)

logger = get_logger(__name__)


def _create_skipped_organizational_record(folder: ExtractedFolder) -> ClassifiedCourseRecord:
    """Create a classified record for an organizational folder that was skipped from LLM calls."""
    return ClassifiedCourseRecord(
        original_name=folder.original_name,
        original_href=folder.original_href,
        source_url=folder.source_url,
        preliminary_status=folder.preliminary_status.value,
        course_title=folder.normalized_name or folder.original_name,
        main_category_id="10",
        main_category_name="Other Technology Topics",
        subcategory="Developer Productivity & CLI Tools",
        tags=["Organizational"],
        title_language="English",
        teaching_language="Unknown",
        confidence=1.0,
        reasoning=(
            "Identified as an organizational directory in Phase 3; "
            "skipped Gemini classification to save API cost."
        ),
        needs_review=False,
    )


def _validate_and_build_record(
    folder: ExtractedFolder,
    classification: GeminiFolderClassification | None,
    taxonomy: Taxonomy,
    error: str | None = None,
) -> ClassifiedCourseRecord:
    """Validate Gemini response against taxonomy and build record preserving URL and name."""
    # Handle failure case
    if not classification or error:
        fallback_cat = taxonomy.get_fallback_category()
        return ClassifiedCourseRecord(
            original_name=folder.original_name,
            original_href=folder.original_href,
            source_url=folder.source_url,
            preliminary_status=folder.preliminary_status.value,
            course_title=folder.normalized_name or folder.original_name,
            main_category_id=fallback_cat.id,
            main_category_name=fallback_cat.name,
            subcategory=fallback_cat.subcategories[0] if fallback_cat.subcategories else "Unknown",
            tags=[],
            title_language="Unknown",
            teaching_language="Unknown",
            confidence=0.0,
            reasoning=error or "Classification failed or produced no output.",
            needs_review=True,
            error_message=error,
        )

    # Validate main category ID
    category_def = taxonomy.get_by_id(classification.main_category_id)
    needs_review = classification.needs_review
    reasoning = classification.reasoning
    main_cat_id = classification.main_category_id
    main_cat_name = category_def.name if category_def else "Unknown"
    subcategory = classification.subcategory

    if not category_def:
        # Invalid category returned by LLM
        fallback = taxonomy.get_fallback_category()
        main_cat_id = fallback.id
        main_cat_name = fallback.name
        needs_review = True
        reasoning += (
            f" (Note: Gemini returned unmapped category ID "
            f"'{classification.main_category_id}'; mapped to fallback)."
        )
        subcategory = fallback.subcategories[0] if fallback.subcategories else "Unknown"
    elif not taxonomy.is_valid_subcategory(category_def.id, classification.subcategory):
        # Invalid subcategory returned by LLM
        needs_review = True
        reasoning += (
            f" (Note: Subcategory '{classification.subcategory}' "
            f"not in taxonomy for category {category_def.name})."
        )

    # Enforce teaching language safety rule
    teaching_lang = classification.teaching_language.strip()
    if not teaching_lang:
        teaching_lang = "Unknown"

    return ClassifiedCourseRecord(
        original_name=folder.original_name,
        original_href=folder.original_href,
        source_url=folder.source_url,
        preliminary_status=folder.preliminary_status.value,
        course_title=classification.course_title.strip() or folder.original_name,
        main_category_id=main_cat_id,
        main_category_name=main_cat_name,
        subcategory=subcategory,
        tags=classification.tags,
        title_language=classification.title_language.strip() or "Unknown",
        teaching_language=teaching_lang,
        confidence=classification.confidence,
        reasoning=reasoning,
        needs_review=needs_review,
    )


def classify_folders(
    extraction_summary: ExtractionSummary,
    taxonomy: Taxonomy | None = None,
    client: Any | None = None,
    settings: Settings | None = None,
) -> ClassificationSummary:
    """Classify folder candidates using Gemini API and the defined taxonomy.

    Requirements:
    - Never passes URLs to Gemini.
    - Skips obvious organizational folders to conserve API usage.
    - Avoids calling Gemini for identical folder names multiple times.
    - Validates taxonomy mappings strictly.
    - Preserves all original folder records and source URLs.

    Args:
        extraction_summary: Output from Phase 3 folder extraction.
        taxonomy: Optional Taxonomy instance (loads default if None).
        client: Optional Gemini client (useful for unit testing with mocks).
        settings: Application settings.

    Returns:
        ClassificationSummary: Enriched classification results.
    """
    cfg = settings or get_settings()
    tax = taxonomy or load_taxonomy(cfg.categories_path)

    summary = ClassificationSummary(
        total_folders_received=len(extraction_summary.folders),
    )

    if not extraction_summary.folders:
        return summary

    # Group folders into:
    # 1. Skip: Obvious organizational folders
    # 2. To classify: Possible courses and unknown folders
    folders_to_classify: list[ExtractedFolder] = []
    classified_records: list[ClassifiedCourseRecord] = []

    for folder in extraction_summary.folders:
        if folder.preliminary_status == CandidateStatus.ORGANIZATIONAL:
            record = _create_skipped_organizational_record(folder)
            classified_records.append(record)
            summary.organizational_folders_skipped += 1
        else:
            folders_to_classify.append(folder)

    if not folders_to_classify:
        summary.records = classified_records
        return summary

    # Cost-control: De-duplicate folder names to classify in this single run
    unique_names: list[str] = []
    seen_names: set[str] = set()
    for f in folders_to_classify:
        if f.original_name not in seen_names:
            seen_names.add(f.original_name)
            unique_names.append(f.original_name)

    logger.info(
        "Classifying %d folders (%d unique names, %d organizational folders skipped)",
        len(folders_to_classify),
        len(unique_names),
        summary.organizational_folders_skipped,
    )

    system_instruction = build_classification_system_prompt(tax)

    # Process in batches according to configured batch size
    batch_size = cfg.classification_batch_size
    gemini_results_by_name: dict[str, GeminiFolderClassification] = {}
    api_error_message: str | None = None

    for i in range(0, len(unique_names), batch_size):
        batch = unique_names[i : i + batch_size]
        user_prompt = build_user_classification_prompt(batch)

        try:
            batch_response = classify_folders_with_gemini(
                folder_names=batch,
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                client=client,
                settings=cfg,
            )
            for item in batch_response.classifications:
                gemini_results_by_name[item.folder_name] = item
        except (GeminiConfigurationError, GeminiAPIError) as err:
            logger.error("Classification error for batch: %s", err)
            api_error_message = str(err)
            summary.api_failures += len(batch)

    # Match classifications back to original folder records
    for folder in folders_to_classify:
        classification = gemini_results_by_name.get(folder.original_name)
        record = _validate_and_build_record(
            folder=folder,
            classification=classification,
            taxonomy=tax,
            error=api_error_message if not classification else None,
        )
        classified_records.append(record)

        if record.error_message:
            pass  # already counted in api_failures
        elif record.needs_review:
            summary.records_requiring_review += 1
        elif record.main_category_id == "10":
            summary.unknown_classifications += 1
        else:
            summary.classified_course_candidates += 1

    summary.records = classified_records
    return summary
