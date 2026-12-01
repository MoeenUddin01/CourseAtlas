"""Unified catalog data models for Phase 5 export workflows."""

from pydantic import BaseModel, Field


class CatalogRecord(BaseModel):
    """Unified catalog record combining Phase 3 folder metadata and Phase 4 classification.

    Preserves original folder names and original source URLs strictly unchanged.
    """

    original_name: str = Field(
        ...,
        description="Exact visible folder name from the directory listing.",
    )
    course_title: str = Field(
        ...,
        description="Clean human-readable course title, or original name fallback.",
    )
    main_category: str = Field(
        default="Unknown",
        description="Main taxonomy category name, or 'Unknown' if unavailable.",
    )
    main_category_id: str = Field(
        default="",
        description="Taxonomy category ID if available.",
    )
    subcategory: str = Field(
        default="Unknown",
        description="Taxonomy subcategory name, or 'Unknown' if unavailable.",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Relevant topic, technology, or status tags.",
    )
    title_language: str = Field(
        default="Unknown",
        description="Detected language of the folder title.",
    )
    teaching_language: str = Field(
        default="Unknown",
        description="Instruction language if explicitly stated, otherwise 'Unknown'.",
    )
    confidence: float | None = Field(
        default=None,
        description="Classification confidence score (0.0-1.0), or None if not classified.",
    )
    reasoning: str = Field(
        default="",
        description="Explanation or status note for the classification.",
    )
    needs_review: bool = Field(
        default=False,
        description="True when human review is recommended or required.",
    )
    review_reason: str | None = Field(
        default=None,
        description="Explicit explanation of why the record requires review.",
    )
    preliminary_status: str = Field(
        default="unknown",
        description="Phase 3 preliminary status (possible_course, organizational, unknown).",
    )
    original_href: str = Field(
        default="",
        description="Raw href attribute extracted from the HTML link.",
    )
    source_url: str = Field(
        ...,
        description="Exact resolved original URL from the scanner.",
    )
    visible_size: str | None = Field(
        default=None,
        description="Visible file/folder size text if provided by the listing.",
    )
    modified_date: str | None = Field(
        default=None,
        description="Visible modification date string if provided by the listing.",
    )
    error_message: str | None = Field(
        default=None,
        description="Classification error message if classification failed.",
    )


class CatalogStatistics(BaseModel):
    """Summary statistics calculated from available scan, extraction, and classification data."""

    source_website: str | None = Field(
        default=None,
        description="Original website URL supplied to the scanner, if available.",
    )
    total_entries_scanned: int | None = Field(
        default=None,
        description="Total visible entries discovered by the scanner, or None if unavailable.",
    )
    total_folders: int | None = Field(
        default=None,
        description="Total folders discovered or processed, or None if unavailable.",
    )
    total_files: int | None = Field(
        default=None,
        description="Total non-folder file entries scanned, or None if unavailable.",
    )
    total_course_candidates: int = Field(
        default=0,
        description="Count of non-organizational folders considered as course candidates.",
    )
    successfully_classified_courses: int = Field(
        default=0,
        description="Count of course candidates with usable classifications not needing review.",
    )
    records_needing_review: int = Field(
        default=0,
        description="Count of course/unknown records flagged for human review.",
    )
    organizational_folders: int = Field(
        default=0,
        description="Count of organizational directories separated from courses.",
    )
    classification_failures: int | None = Field(
        default=None,
        description="Count of failed classifications, or None if classification was not run.",
    )
    category_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Distribution of main categories across course candidate records.",
    )


class Catalog(BaseModel):
    """Organized catalog bundle containing all records, grouped views, and statistics."""

    source_website: str | None = Field(
        default=None,
        description="Original scanned website URL if available.",
    )
    records: list[CatalogRecord] = Field(
        default_factory=list,
        description="All unified catalog records.",
    )
    catalog_records: list[CatalogRecord] = Field(
        default_factory=list,
        description="Course candidates with successful, usable classifications.",
    )
    review_records: list[CatalogRecord] = Field(
        default_factory=list,
        description="Records flagged for human review due to failure, uncertainty, or gaps.",
    )
    organizational_records: list[CatalogRecord] = Field(
        default_factory=list,
        description="Organizational folders excluded from main course catalog.",
    )
    statistics: CatalogStatistics = Field(
        default_factory=CatalogStatistics,
        description="Calculated summary statistics for the catalog.",
    )
