"""CSV (.csv) exporter for CourseAtlas catalogs."""

import csv
from pathlib import Path

from course_atlas.catalog.models import Catalog, CatalogRecord

CSV_HEADERS = [
    "course_title",
    "original_name",
    "main_category",
    "subcategory",
    "tags",
    "title_language",
    "teaching_language",
    "confidence",
    "needs_review",
    "review_reason",
    "preliminary_status",
    "reasoning",
    "original_href",
    "source_url",
    "visible_size",
    "modified_date",
]


def _record_to_csv_row(record: CatalogRecord) -> list[str]:
    """Convert a CatalogRecord into an ordered flat list of plain CSV values."""
    confidence_str = f"{record.confidence:.2f}" if record.confidence is not None else ""
    return [
        record.course_title,
        record.original_name,
        record.main_category,
        record.subcategory,
        ", ".join(record.tags),
        record.title_language,
        record.teaching_language,
        confidence_str,
        "true" if record.needs_review else "false",
        record.review_reason or "",
        record.preliminary_status,
        record.reasoning,
        record.original_href,
        record.source_url,
        record.visible_size or "",
        record.modified_date or "",
    ]


def export_catalog_to_csv(catalog: Catalog, output_path: Path) -> Path:
    """Export all catalog records to UTF-8 (with BOM) CSV without Excel formulas."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        for record in catalog.records:
            writer.writerow(_record_to_csv_row(record))

    return output_path
