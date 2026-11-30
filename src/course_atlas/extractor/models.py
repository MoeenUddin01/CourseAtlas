"""Data models for extracted folder records and candidates in Phase 3."""

from enum import StrEnum

from pydantic import BaseModel, Field


class CandidateStatus(StrEnum):
    """Preliminary heuristic status for an extracted directory.

    Note: These are preliminary labels to separate obvious organizational
    directories (e.g. assets, resources) from potential course candidates.
    Actual intelligent classification will be performed by LLM in Phase 4.
    """

    POSSIBLE_COURSE = "possible_course"
    ORGANIZATIONAL = "organizational"
    UNKNOWN = "unknown"


class ExtractedFolder(BaseModel):
    """Represents a clean, structured directory record extracted from scanner results.

    Preserves the original displayed name and source URL without modification.
    """

    original_name: str = Field(
        ...,
        description="The exact visible folder name as displayed on the page.",
    )
    original_href: str = Field(
        ...,
        description="The raw href attribute extracted from the link tag.",
    )
    source_url: str = Field(
        ...,
        description="The resolved absolute original URL from the scanner.",
    )
    entry_type: str = Field(
        default="directory",
        description="Type of entry, always 'directory' for folder records.",
    )
    preliminary_status: CandidateStatus = Field(
        default=CandidateStatus.UNKNOWN,
        description="Preliminary heuristic status (possible_course, organizational, unknown).",
    )
    visible_size: str | None = Field(
        default=None,
        description="Visible size metadata if available from listing.",
    )
    modified_date: str | None = Field(
        default=None,
        description="Visible modification date metadata if available from listing.",
    )
    normalized_name: str | None = Field(
        default=None,
        description="Optional clean comparison name (spaces decoded, trailing slashes removed).",
    )


class ExtractionSummary(BaseModel):
    """Container summarizing the extraction pipeline output and statistics."""

    folders: list[ExtractedFolder] = Field(
        default_factory=list,
        description="List of successfully extracted unique folders.",
    )
    total_visible_entries: int = Field(
        default=0,
        description="Total entries received from scanner.",
    )
    total_directories: int = Field(
        default=0,
        description="Total directory entries identified by scanner.",
    )
    total_files: int = Field(
        default=0,
        description="Total file entries identified by scanner.",
    )
    total_unknown_entries: int = Field(
        default=0,
        description="Total unknown entries from scanner.",
    )
    duplicates_removed: int = Field(
        default=0,
        description="Count of duplicate directory entries removed by identical URL.",
    )
    removed_duplicate_urls: list[str] = Field(
        default_factory=list,
        description="List of duplicate URLs that were omitted.",
    )

    @property
    def total_possible_courses(self) -> int:
        return sum(
            1 for f in self.folders if f.preliminary_status == CandidateStatus.POSSIBLE_COURSE
        )

    @property
    def total_organizational(self) -> int:
        return sum(
            1 for f in self.folders if f.preliminary_status == CandidateStatus.ORGANIZATIONAL
        )

    @property
    def total_status_unknown(self) -> int:
        return sum(1 for f in self.folders if f.preliminary_status == CandidateStatus.UNKNOWN)
