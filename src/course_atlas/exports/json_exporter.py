"""JSON (.json) exporter for CourseAtlas catalogs."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from course_atlas.catalog.models import Catalog, CatalogRecord


def _record_to_json_dict(record: CatalogRecord) -> dict[str, Any]:
    """Serialize a CatalogRecord into a flat, stable JSON dictionary."""
    return {
        "original_name": record.original_name,
        "course_title": record.course_title,
        "main_category": record.main_category,
        "subcategory": record.subcategory,
        "tags": list(record.tags),
        "title_language": record.title_language,
        "teaching_language": record.teaching_language,
        "confidence": record.confidence,
        "needs_review": record.needs_review,
        "review_reason": record.review_reason,
        "preliminary_status": record.preliminary_status,
        "reasoning": record.reasoning,
        "original_href": record.original_href,
        "source_url": record.source_url,
        "visible_size": record.visible_size,
        "modified_date": record.modified_date,
    }


def export_catalog_to_json(
    catalog: Catalog,
    output_path: Path,
    exported_at: datetime | None = None,
    application_name: str = "CourseAtlas",
) -> Path:
    """Export the catalog to valid UTF-8 JSON with Unicode characters preserved."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = exported_at or datetime.now(UTC)

    payload = {
        "metadata": {
            "application": application_name,
            "exported_at": timestamp.isoformat(),
            "source_website": catalog.source_website,
            "total_records": len(catalog.records),
        },
        "courses": [_record_to_json_dict(record) for record in catalog.records],
    }

    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    return output_path
