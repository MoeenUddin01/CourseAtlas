"""Data models representing scanner results and directory entries."""

from enum import StrEnum

from pydantic import BaseModel, Field


class EntryType(StrEnum):
    """Classification of an entry discovered on a directory listing page."""

    DIRECTORY = "directory"
    FILE = "file"
    UNKNOWN = "unknown"


class DirectoryEntry(BaseModel):
    """Represents a single visible entry (link) on a directory listing page.

    Both the original href and the resolved absolute URL are explicitly preserved.
    """

    name: str = Field(
        ...,
        description="Visible display text or label of the link in the HTML.",
    )
    original_href: str = Field(
        ...,
        description="The raw href attribute extracted from the <a> tag.",
    )
    resolved_url: str = Field(
        ...,
        description="Full absolute URL resolved against the base page URL.",
    )
    entry_type: EntryType = Field(
        default=EntryType.UNKNOWN,
        description="Determined type of the entry (directory, file, or unknown).",
    )
    size: str | None = Field(
        default=None,
        description="Visible file size text if present in the listing (e.g. '1.5M').",
    )
    modified_date: str | None = Field(
        default=None,
        description="Visible modification date string if present in the listing.",
    )


class ScanResult(BaseModel):
    """Summary of directory scanning for a single user-supplied URL."""

    url: str = Field(
        ...,
        description="The requested website URL.",
    )
    is_directory_listing: bool = Field(
        ...,
        description="True if the page was recognized as a directory listing.",
    )
    entries: list[DirectoryEntry] = Field(
        default_factory=list,
        description="List of discovered directory entries.",
    )
    message: str | None = Field(
        default=None,
        description="Informational or warning message (e.g. if page is unsupported).",
    )

    @property
    def total_entries(self) -> int:
        return len(self.entries)

    @property
    def total_directories(self) -> int:
        return sum(1 for e in self.entries if e.entry_type == EntryType.DIRECTORY)

    @property
    def total_files(self) -> int:
        return sum(1 for e in self.entries if e.entry_type == EntryType.FILE)

    @property
    def total_unknown(self) -> int:
        return sum(1 for e in self.entries if e.entry_type == EntryType.UNKNOWN)
